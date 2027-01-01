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
B = load("l9_expression_bridge", SKILL / "scripts" / "native_compiler_bridge.py")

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
WORKFLOW, CASES = "workflow-spec.yaml", "conformance/fixture-cases.yaml"
LAWS, REQUEST = "conformance/invariants.yaml", "contracts/TallyRequest.yaml"
REQUEST_REF, GHOST = "urn:disposable:tally:TallyRequest:1.0", "urn:disposable:tally:Ghost:1.0"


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
    shared: tempfile.TemporaryDirectory[str]
    authority: Authority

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

    def assert_sound(self, report: dict[str, Any]) -> dict[str, Any]:
        """Nothing is wrong except that no compiler was asked."""
        self.assertEqual([f["code"] for f in report["findings"]], ["COMPILER_NOT_SUPPLIED"])
        review: dict[str, Any] = report["for_review"]
        return review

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

    def test_fields_other_products_read(self) -> None:
        # IdeaOS binds a handoff to these. A change here needs a new version in the schema name.
        report = self.qualify(self.specimen().write())
        self.assertEqual(report["schema"], "l9.arch-expression.compiler-qualification-local/v1")
        for name in ("outcome", "pack_digest", "for_review", "awaiting_realization", "compiler"):
            self.assertIn(name, report)
        self.assertEqual(set(report["skill"]), {"name", "version"})
        states = report["qualification"]
        self.assertLessEqual(
            {"source_sha256", "omission_inventory_reconciled"}, set(states["donor_fidelity"])
        )
        self.assertIn("capture_revision", states["canonical_authority"])
        self.assertIn("recorded", states["independent_architectural_review"])
        self.assertLessEqual(
            {"code", "stages", "owner", "detail", "repair"}, set(report["findings"][0])
        )

    def test_qualifying_writes_nothing_into_the_pack_or_the_skill(self) -> None:
        made = self.specimen().write()
        before = (Q.tree_digest(made.pack), sorted(p for p in SKILL.rglob("*")))
        self.qualify(made)
        self.assertEqual(before, (Q.tree_digest(made.pack), sorted(p for p in SKILL.rglob("*"))))

    def run_command(self, *argv: str) -> tuple[int, str]:
        printed = io.StringIO()
        with (
            mock.patch.object(sys, "argv", ["x", *argv]),
            contextlib.redirect_stdout(printed),
            contextlib.redirect_stderr(io.StringIO()),
        ):
            return Q.main(), printed.getvalue()

    def test_report_path_inside_the_pack_or_the_skill_is_refused(self) -> None:
        made = self.specimen().write()
        for target in (made.pack / "report.json", SKILL / "report.json"):
            code, _ = self.run_command("qualify", str(made.pack), "--out", str(target))
            self.assertEqual((code, target.exists()), (3, False))

    def test_whatever_stops_the_stage_is_reported_as_not_run(self) -> None:
        made = self.specimen().write()
        out = self.base / "report.json"
        for broken in ("- a list\n", "schema: [\n", "artifacts: 7\nclaims: {a: 1}\n"):
            with self.subTest(broken):
                (made.pack / "capture.yaml").write_text(broken)
                code, printed = self.run_command("qualify", str(made.pack), "--out", str(out))
                self.assertIn(code, (2, 3))
                self.assertEqual(json.loads(printed), json.loads(out.read_text()))


class TestCompilerInputs(QualificationCase):
    """The compiler reads the disk. What it can see, this stage must see the same way."""

    def surface(self, made: Any, path: str) -> None:
        entry = {"path": path, "semantic_role": "operation_contract", "coordinate": GHOST}
        made.edit(
            REPOSITORY, lambda d: d["source_surfaces"]["authoritative"]["domain"].append(entry)
        )

    def test_file_the_compiler_would_read_differently(self) -> None:
        text = f"id: {GHOST}\nfields: {{a: {{type: integer}}}}\n"

        def link(root: Path) -> None:
            outside = self.base / "outside.yaml"
            outside.write_text(text)
            (root / "contracts/Ghost.yaml").symlink_to(outside)

        def twice(root: Path) -> None:
            (root / "contracts/Ghost.yaml").write_text(f"{text}fields: {{b: {{type: string}}}}\n")

        for why, place in (("a link", link), ("a duplicate key", twice)):
            with self.subTest(why):
                made = S.node(self.base / why, self.authority.first, self.authority.root)
                self.surface(made, "contracts/Ghost.yaml")
                made.write()
                place(made.pack / S.SOURCE)
                finding = self.assert_repair(self.qualify(made), "UNREADABLE_COMPILER_INPUT")
                self.assertEqual(finding["artifact"], f"{S.SOURCE}/contracts/Ghost.yaml")

    def test_link_anywhere_in_the_pack(self) -> None:
        for kind in ("node", "concept"):
            with self.subTest(kind):
                made = getattr(S, kind)(
                    self.base / kind, self.authority.first, self.authority.root
                ).write()
                outside = self.base / "outside.txt"
                outside.write_text("can change without the pack changing")
                (made.pack / "sources/attachment.txt").symlink_to(outside)
                finding = self.assert_repair(self.qualify(made), "LINK_IN_PACK")
                self.assertEqual(finding["artifact"], "sources/attachment.txt")

    def test_pack_digest_covers_every_file(self) -> None:
        # Regression: a cache directory was skipped, so its files could change unnoticed.
        made = self.specimen().write()
        before = self.qualify(made)["pack_digest"]
        for name in ("__pycache__/note.txt", ".hidden", "README.md"):
            with self.subTest(name):
                extra = made.pack / name
                extra.parent.mkdir(exist_ok=True)
                extra.write_text("something")
                after = self.qualify(made)["pack_digest"]
                self.assertNotEqual(after, before)
                before = after

    def test_linked_folder_stops_the_native_checks(self) -> None:
        # Regression: the copy kept the link, and stand-ins were written into the real folder.
        made = self.specimen().write()
        outside = self.base / "real-repository"
        outside.mkdir()
        (made.pack / S.SOURCE / "src").symlink_to(outside)
        compiler = {"origin_matches": True, "published": True, "modified": False}
        args = Namespace(pack=made.pack, target_binding=None)
        result = Q.Qualification()
        with mock.patch.object(Q, "bridge") as native:
            pack = Q.fidelity.open_pack(made.pack)
            authority = Q.Authority.read(self.authority.root, self.authority.first)
            Q.judge_native(result, pack, args, compiler, authority)
        native.assert_not_called()
        self.assertFalse(result.verified(Q.NATIVE))
        self.assert_repair(self.qualify(made), "UNREADABLE_COMPILER_INPUT")

    def test_no_stand_in_is_written_through_a_link(self) -> None:
        # Regression: package files skipped the check that every other stand-in passes.
        copy, outside = self.base / "copy", self.base / "real-repository"
        (copy / "src/tally").mkdir(parents=True)
        outside.mkdir()
        (copy / "src/tally/__init__.py").symlink_to(outside / "planted.py")
        writer = B.StandIns.__new__(B.StandIns)
        writer.root = copy
        with self.assertRaisesRegex(ValueError, "outside the disposable copy"):
            writer.packages("src/tally/service.py", "src")
        self.assertEqual(list(outside.iterdir()), [])

    def test_file_the_capture_never_mentions(self) -> None:
        made = self.specimen().write()
        for name in ("sources/brief.txt", f"{S.SOURCE}/src/tool.py", "README.md"):
            target = made.pack / name
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text("x")
        review = self.assert_sound(self.qualify(made))
        self.assertEqual(
            review["files_the_capture_does_not_list"],
            [f"{S.SOURCE}/src/tool.py", "sources/brief.txt"],
        )
        (made.pack / S.SOURCE / "contracts/Refund.yaml").write_text("fields: {a: integer}\n")
        finding = self.assert_repair(self.qualify(made), "UNLISTED_FILE")
        self.assertEqual(finding["artifact"], f"{S.SOURCE}/contracts/Refund.yaml")
        self.assertNotIn("source_surfaces", finding["repair"])

    def test_file_named_as_a_donor_that_is_not_in_the_pack(self) -> None:
        # Regression: source.path hid any file, though it is read only when the donor is bundled.
        forgotten = f"{S.SOURCE}/contracts/Refund.yaml"

        def external(capture: dict[str, Any]) -> None:
            capture["source"].update(accessibility="external_exact", path=forgotten)

        made = self.specimen().write(external)
        (made.pack / forgotten).write_text("fields: {a: integer}\n")
        report = self.qualify(made)
        self.assertEqual(self.assert_repair(report, "UNLISTED_FILE")["artifact"], forgotten)
        warnings = Q.audit(made.pack, str(made.donor))["warnings"]
        said = [w["message"] for w in warnings if w["code"] == "UNLISTED_FILE"]
        self.assertTrue(said and forgotten in said[0], warnings)

    def test_capital_yaml_suffix_is_renamed_first(self) -> None:
        # Regression: tracing cannot start, because only a lower-case suffix is parsed.
        made = self.specimen().write()
        (made.pack / S.SOURCE / "contracts/Refund.YAML").write_text("a: integer\n")
        finding = self.assert_repair(self.qualify(made), "UNLISTED_FILE")
        self.assertIn("rename it to end in .yaml", finding["repair"])

    def test_unlisted_json_gets_a_repair_that_can_be_done(self) -> None:
        # Regression: listing a JSON file only traded this finding for ORPHAN_ARTIFACT.
        for name in ("contracts/refund.json", "contracts/REFUND.JSON"):
            with self.subTest(name):
                made = self.specimen().write()
                (made.pack / S.SOURCE / name).write_text('{"a": 1}\n')
                finding = self.assert_repair(self.qualify(made), "UNLISTED_FILE")
                self.assertIn("rewrite it as YAML", finding["repair"])
                self.assertIn("source_surfaces", finding["repair"])

    def test_unchanged_file_of_the_existing_product_needs_no_mention(self) -> None:
        made, baseline = S.change(self.base, self.authority.first, self.authority.root)
        made.write()
        for root, text in ((baseline, "a: 1\n"), (made.pack / S.SOURCE, "a: 1\n")):
            (root / "settings.yaml").write_text(text)
        self.assert_sound(self.qualify(made, baseline=str(baseline)))
        (made.pack / S.SOURCE / "settings.yaml").write_text("a: 2\n")
        self.assert_repair(self.qualify(made, baseline=str(baseline)), "UNLISTED_FILE")

    def test_record_that_captures_nothing(self) -> None:
        def empty(capture: dict[str, Any]) -> None:
            capture.update(claims=[], artifacts=[])
            capture["coverage"]["material_claim_ids"] = []
            for row in capture["message_coverage"]:
                row.update(assessment="immaterial", claim_ids=[])

        report = self.qualify(self.specimen("concept").write(empty))
        self.assert_repair(report, "NOTHING_CAPTURED")
        self.assert_repair(report, "UNLISTED_FILE")

    def test_native_root_among_the_donor_material(self) -> None:
        made = self.specimen()
        made.source = "sources/product"
        self.assert_repair(self.qualify(made.write()), "NATIVE_ROOT_UNDER_SOURCES")

    def test_paths_that_are_not_plain(self) -> None:
        for path in ("contracts/../contracts/TallyRequest.yaml", "/etc/hosts", "../capture.yaml"):
            with self.subTest(path):
                made = self.specimen().write()
                self.surface(made, path)
                document = yaml.safe_dump(made.files[REPOSITORY], sort_keys=False)
                (made.pack / S.SOURCE / REPOSITORY).write_text(document)
                self.assert_repair(self.qualify(made), "UNREADABLE_COMPILER_INPUT")

    def test_files_nobody_captured(self) -> None:
        cases = {
            "inside a declared directory": ("more/anything.yaml", "more"),
            "the catalog the compiler always reads": ("contracts/compiler-core.yaml", None),
        }
        for why, (file, declared) in cases.items():
            with self.subTest(why):
                made = S.node(self.base / file, self.authority.first, self.authority.root)
                if declared:
                    self.surface(made, declared)
                made.write()
                target = made.pack / S.SOURCE / file
                target.parent.mkdir(exist_ok=True)
                target.write_text("contracts: []\n")
                finding = self.assert_repair(self.qualify(made), "UNCAPTURED_COMPILER_INPUT")
                self.assertEqual(finding["artifact"], f"{S.SOURCE}/{file}")

    def test_root_hidden_from_the_capture_is_still_judged(self) -> None:
        def hide(capture: dict[str, Any]) -> None:
            path = f"{S.SOURCE}/{TOPOLOGY}"
            capture["artifacts"] = [a for a in capture["artifacts"] if a["path"] != path]

        made = self.specimen().edit(TOPOLOGY, lambda d: d["purpose"].update(statement="TBD"))
        report = self.qualify(made.write(hide))
        self.assert_repair(report, "UNCAPTURED_COMPILER_INPUT")
        self.assert_repair(report, "PLACEHOLDER_VALUE")

    def test_format_whose_values_cannot_be_traced(self) -> None:
        made = self.specimen()
        self.surface(made, "contracts/ghost.json")
        made.write()
        (made.pack / S.SOURCE / "contracts/ghost.json").write_text('{"amount": 500}')
        self.assert_repair(self.qualify(made), "UNTRACEABLE_COMPILER_INPUT")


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
        review = self.assert_sound(self.qualify(made.write()))
        self.assertEqual([e["pointer"] for e in review["exclusions"]], ["/deployment/model"])

    def test_behavior_is_never_a_coordinate(self) -> None:
        for pointer in (
            "/fixture_cases/0/expect/assertions/0/operand",
            "/fixture_cases/0/expect/assertions/0/predicate",
            "/fixture_cases/0/disposition",
        ):
            with self.subTest(pointer):
                made = self.specimen()
                made.untraced[(CASES, pointer)] = "coordinate: name"
                report = self.qualify(made.write())
                self.assert_repair(report, "FABRICATED_OR_UNPROVEN_VALUE")

    def test_coined_names_pass_and_public_ones_are_shown_first(self) -> None:
        made = self.specimen()
        made.untraced[(TOPOLOGY, "/interfaces/actions/0/id")] = "coordinate: action name"
        made.untraced[(CASES, "/fixture_cases/0/id")] = "coordinate: case name"
        made.untraced[(CASES, "/fixture_cases/0/when/steps/0/operation")] = "coordinate: the action"
        review = self.assert_sound(self.qualify(made.write()))
        self.assertEqual(
            [e["value"] for e in review["public_names_the_author_coined"]], ["tally.sum"]
        )
        self.assertEqual(len(review["other_names"]), 2)

    def test_canonical_claim_needs_the_ledger_value(self) -> None:
        good = "semantics/product_kinds.yaml#/kinds/node/deployment_model"
        for refs, holds in (([], False), ([good], True), ([good.replace("node", "x")], False)):
            with self.subTest(refs):

                def bind(capture: dict[str, Any], cited: list[str] = refs) -> None:
                    claim = next(
                        c for c in capture["claims"] if c["semantic_key"].endswith("#deployment")
                    )
                    claim.update(decision_basis="canonical_binding", authority_refs=cited)

                report = self.qualify(self.specimen().write(bind))
                if holds:
                    self.assert_sound(report)
                else:
                    self.assert_repair(report, "CANONICAL_VALUE_UNPROVEN")

    def test_what_only_a_reader_can_judge_is_listed(self) -> None:
        made = self.specimen().edit(WORKFLOW, lambda d: d.update(preconditions=[]))
        review = self.assert_sound(self.qualify(made.write()))
        self.assertIn("/preconditions", [e["pointer"] for e in review["empty_declarations"]])
        self.assertIn(
            "/deployment/model",
            [e["pointer"] for e in review["values_absent_from_their_evidence"]],
        )

    def test_number_that_contradicts_the_words_behind_it(self) -> None:
        # A value can be traced to the very claim it contradicts. Pointing is not agreeing.
        words = "It is version 0.1.0 and needs Python 3.12 or later."

        def say(capture: dict[str, Any]) -> None:
            claim = next(c for c in capture["claims"] if c["semantic_key"].endswith("#packaging"))
            claim["statement"] = words

        for version, python, wrong in (
            ("0.1.0", ">=3.12", []),
            ("9.9.9", ">=3.12", ["/packaging/version"]),
            ("0.1.0", ">=3.9", ["/packaging/requires_python"]),
        ):
            with self.subTest(version=version, python=python):
                made = self.specimen().edit(
                    REPOSITORY,
                    lambda d, v=version, p=python: d["packaging"].update(
                        version=v, requires_python=p
                    ),
                )
                report = self.qualify(made.write(say))
                found = [
                    f["pointer"]
                    for f in report["findings"]
                    if f["code"] == "NUMBER_CONTRADICTS_EVIDENCE"
                ]
                self.assertEqual(found, wrong)

    def test_order_that_differs_from_the_words_behind_it_is_shown(self) -> None:
        def say(capture: dict[str, Any]) -> None:
            for claim in capture["claims"]:
                if claim["semantic_key"].endswith("#requirements"):
                    claim["statement"] = "Whole numbers first, then the total."

        for items, shown in (
            (["the total", "whole numbers"], True),
            (["whole numbers", "the total"], False),
        ):
            with self.subTest(items):
                made = self.specimen().edit(
                    TOPOLOGY, lambda d, i=items: d["requirements"].update(hard_constraints=i)
                )
                review = self.assert_sound(self.qualify(made.write(say)))
                listed = [e["value"] for e in review.get("order_differs_from_the_evidence", [])]
                self.assertEqual(items in listed, shown)

    def test_sentence_cut_into_a_key(self) -> None:
        def split(capture: dict[str, Any]) -> None:
            capture["claims"][0].update({"it is a list of tags": None})

        self.assert_repair(self.qualify(self.specimen().write(split)), "CAPTURE_TEXT_CUT")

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
                kept = report["for_review"].get("claims_kept_from_the_compiler", [])
                self.assertEqual([k["reason"] for k in kept], [reason] if not codes else [])

    def test_blocking_unknown_missing_from_the_roots(self) -> None:
        made = self.specimen()
        made.unknowns = [self.unknown("U-RETENTION", blocking=True)]
        self.assert_repair(self.qualify(made.write()), "UNKNOWN_ERASED")

    def test_unknown_value_with_an_emptied_unknown_list(self) -> None:
        made = self.specimen().edit(
            TOPOLOGY,
            lambda d: d["identity"]["dimensions"]["release"].update(identity_ref="Unknown"),
        )
        finding = self.assert_repair(self.qualify(made.write()), "UNKNOWN_ERASED")
        self.assertEqual(finding["pointer"], "/identity/dimensions/release/identity_ref")

    def test_unknown_value_named_by_a_captured_open_question(self) -> None:
        pointer = "/identity/dimensions/release/identity_ref"
        made = self.specimen()
        made.unknowns = [self.unknown("U-RELEASE", blocking=False)]
        made.edit(
            TOPOLOGY,
            lambda d: (
                d["identity"]["dimensions"]["release"].update(identity_ref="Unknown"),
                d["unknowns"]["non_material"].append({"id": "U-RELEASE", "subject": pointer}),
            ),
        )
        review = self.assert_sound(self.qualify(made.write()))
        self.assertEqual([q["id"] for q in review["open_questions"]], ["U-RELEASE"])

    def test_open_question_outside_the_two_lists(self) -> None:
        for name, block in (
            (TOPOLOGY, {"material": [], "non_material": [], "blocking": ["Who may call it?"]}),
            (REPOSITORY, ["Who may call it?"]),
        ):
            with self.subTest(name):
                made = self.specimen().edit(name, lambda d, b=block: d.update(unknowns=b))
                self.assert_repair(self.qualify(made.write()), "UNKNOWNS_MALFORMED")

    def test_open_question_only_the_root_knows(self) -> None:
        made = self.specimen().edit(
            TOPOLOGY, lambda d: d["unknowns"]["non_material"].append("What is it for?")
        )
        self.assert_repair(self.qualify(made.write()), "UNKNOWN_NOT_CAPTURED")

    def test_material_unknown_claim_blocks_until_an_accepted_claim_postpones_it(self) -> None:
        for link, blocked in ((None, True), ("C-INVENTED", True), ("C1", False)):
            with self.subTest(link):

                def ask(capture: dict[str, Any], by: str | None = link) -> None:
                    first = capture["claims"][0]
                    capture["claims"].append(
                        {
                            **first,
                            "id": "Q1",
                            "semantic_key": "callers",
                            "statement": "Who may call this is undecided.",
                            "disposition": "unknown",
                            "decision_basis": "unresolved",
                            "expression": [],
                        }
                    )
                    capture["unknowns"] = [self.unknown("Q1", blocking=False)]
                    capture["coverage"]["material_claim_ids"].append("Q1")
                    capture["message_coverage"][0]["claim_ids"].append("Q1")
                    if by:
                        deferral = [{"claim_id": "Q1", "deferred_by": by}]
                        capture["realization"] = {"deferred_unknowns": deferral}

                report = self.qualify(self.specimen().write(ask))
                if blocked:
                    finding = self.found(report, "MATERIAL_UNKNOWN")
                    self.assertEqual(finding["owner"], "architecture")
                else:
                    self.assert_sound(report)

    def test_value_an_open_question_leaves_out_is_the_owners_not_a_defect(self) -> None:
        pointer = "/purpose/statement"
        for named, codes in ((pointer, []), ("elsewhere", ["FABRICATED_OR_UNPROVEN_VALUE"])):
            with self.subTest(named):
                made = self.specimen()
                made.unknowns = [self.unknown("U-PURPOSE", blocking=True)]
                entry = {"id": "U-PURPOSE", "question": "What is it for?", "pointer": named}
                made.untraced[(TOPOLOGY, pointer)] = "unknown: not decided"
                made.edit(
                    TOPOLOGY,
                    lambda d, e=entry: (
                        d["purpose"].update(statement="Unknown"),
                        d["unknowns"]["material"].append(e),
                    ),
                )
                report = self.qualify(made.write())
                self.assertEqual(self.found(report, "MATERIAL_UNKNOWN")["owner"], "architecture")
                repairs = [f["code"] for f in report["findings"] if f["owner"] == "expression"]
                self.assertEqual([c for c in repairs if c != "UNKNOWN_ERASED"], codes)

    def test_unresolved_acceptance_is_an_open_question(self) -> None:
        made = self.specimen().edit(
            CASES, lambda d: d["fixture_cases"][0].update(disposition="unresolved")
        )
        report = self.qualify(made.write())
        self.assertEqual(self.found(report, "MATERIAL_UNKNOWN")["pointer"], "/fixture_cases/0")
        self.assertEqual(report["outcome"], "BLOCKED_ON_OWNER")

    def unknown(self, ident: str, *, blocking: bool) -> dict[str, Any]:
        return {
            "id": ident,
            "question": "What was not decided?",
            "owner": "founder",
            "blocking": blocking,
            "resolution_needed": "a decision",
        }

    def test_placeholder_is_not_a_value(self) -> None:
        made = self.specimen().edit(TOPOLOGY, lambda d: d["purpose"].update(statement="TBD"))
        self.assert_repair(self.qualify(made.write()), "PLACEHOLDER_VALUE")

    def test_material_unknown_blocks_on_its_owner_and_asks_for_no_repair(self) -> None:
        made = self.specimen()
        made.unknowns = [self.unknown("U-RETENTION", blocking=True)]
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
            "a misspelled scope with no version": lambda d: d["boundary"].update(
                authority_boundary_refs=["l9.contract/authority-boundry"]
            ),
            "a contract name with a space": lambda d: required(d, "l9.contract/ghost contract@1"),
            "undeclared result contract": lambda d: d["interfaces"]["actions"][0].update(
                result_contract_ref="urn:disposable:tally:Ghost:1.0"
            ),
        }
        for why, change in cases.items():
            with self.subTest(why):
                report = self.qualify(self.specimen().edit(TOPOLOGY, change).write())
                self.assert_repair(report, "UNRESOLVED_REFERENCE")

    def test_unresolved_references_outside_the_topology(self) -> None:
        cases = {
            "a workflow input": (
                WORKFLOW,
                lambda d: next(iter(d["inputs"]["required"].values())).update(contract=GHOST),
            ),
            "a product rule": (
                CASES,
                lambda d: d["fixture_cases"][0]["source_law_refs"].append("TALLY-GHOST-777"),
            ),
        }
        for why, (name, change) in cases.items():
            with self.subTest(why):
                report = self.qualify(self.specimen().edit(name, change).write())
                self.assert_repair(report, "UNRESOLVED_REFERENCE")

    def test_namespace_nobody_registers_is_reported_not_failed(self) -> None:
        made = self.specimen().edit(
            TOPOLOGY,
            lambda d: d["capabilities"]["requires"].append(
                {"capability_ref": "l9.capability/memory@1"}
            ),
        )
        listed = self.assert_sound(self.qualify(made.write()))["references_no_ledger_registers"]
        self.assertIn("l9.capability/memory@1", [e["ref"] for e in listed])

    def test_prose_masquerading_as_a_contract(self) -> None:
        prose = "Send some numbers in whatever shape is sensible."
        cases = {
            "a description": {"description": prose},
            "a behavior": {"behavior": prose},
            "typed fields that are empty": {"description": prose, "fields": {}},
            "sentences in a list": {"rules": [prose, "Handle errors gracefully."]},
        }
        for why, content in cases.items():
            with self.subTest(why):
                made = self.specimen()
                kept = {k: made.files[REQUEST][k] for k in ("schema", "id")}
                made.files[REQUEST] = {**kept, **content}
                self.assert_repair(self.qualify(made.write()), "PROSE_ONLY_CONTRACT")

    def test_contract_file_that_is_another_contract(self) -> None:
        made = self.specimen().edit(REQUEST, lambda d: d.update(id="urn:other:Invoice:9.9"))
        self.assert_repair(self.qualify(made.write()), "IDENTITY_MISMATCH")

    def test_json_schema_contract_is_known_by_its_id(self) -> None:
        made = self.specimen()
        made.files[REQUEST] = {
            "$schema": "https://json-schema.org/draft/2020-12/schema",
            "$id": REQUEST_REF,
            "type": "object",
            "properties": {"entries": {"type": "array", "items": {"type": "integer"}}},
        }
        self.assert_sound(self.qualify(made.write()))

    def test_rule_no_case_would_break(self) -> None:
        def drop(document: dict[str, Any]) -> None:
            document["fixture_cases"].pop(1)

        report = self.qualify(self.specimen().edit(CASES, drop).write())
        finding = self.assert_repair(report, "RULE_WITHOUT_ACCEPTANCE_CASE")
        self.assertEqual(finding["artifact"], f"{S.SOURCE}/{LAWS}")
        self.assertEqual(report["for_review"]["operations_with_one_case"], ["tally.sum"])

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
        other = "disposable.other"
        cases = {
            REPOSITORY: lambda d: d["product_binding"].update(product_ref=other),
            TOPOLOGY: lambda d: d["identity"]["dimensions"]["product"].update(identity_ref=other),
        }
        for name, change in cases.items():
            with self.subTest(name):
                report = self.qualify(self.specimen().edit(name, change).write())
                self.assert_repair(report, "IDENTITY_MISMATCH")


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

        # The cited ledger did not move, but another one did, and it can change what the cited
        # one means. A binding is current only when the whole set is.
        def cite_unmoved(capture: dict[str, Any]) -> None:
            raw = yaml.safe_dump(LEDGERS["contracts.yaml"]).encode()
            digest = hashlib.sha256(raw).hexdigest()
            capture["canonical"]["sources"] = [
                {"ref": "semantics/contracts.yaml", "digest": digest}
            ]

        self.assertEqual(
            self.judge(self.specimen().write(cite_unmoved), self.authority.second),
            ["STALE_AUTHORITY_BINDING:expression"],
        )

    def test_another_commit_with_the_same_ledgers_is_the_same_law(self) -> None:
        self.authority.git("commit", "-q", "--allow-empty", "--no-gpg-sign", "-m", "y")
        same = self.authority.git("rev-parse", "HEAD")
        self.addCleanup(self.authority.git, "update-ref", "HEAD", self.authority.second)
        made = S.node(self.base, self.authority.second, self.authority.root)
        made.write(lambda c: c["canonical"].update(revision=same))
        self.assertEqual(self.judge(made, self.authority.second), [])

    def test_coordinates_that_are_not_real(self) -> None:
        cases = {
            "AUTHORITY_REVISION_UNAVAILABLE:operator": {"revision": "f" * 40},
            "AUTHORITY_REVISION_INEXACT:expression": {"revision": "main"},
            "AUTHORITY_REPOSITORY_UNKNOWN:expression": {"repository": "someone/fork"},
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


class TestCompilerIdentity(QualificationCase):
    def select(self, root: Path) -> dict[str, Any]:
        facts = {"compiler_version": "1", "authority_revision": "a" * 40}
        described = {**facts, "loaded_from": str(root.resolve() / "src")}
        with mock.patch.object(Q, "bridge", return_value=described):
            selected: dict[str, Any] = Q.select_compiler(Namespace(compiler_root=str(root)))
        return {k: selected[k] for k in ("origin_matches", "published", "modified")}

    def run_git(self, root: Path, *args: str) -> None:
        subprocess.run(
            ["git", "-C", str(root), *args], env=GIT_ENV, check=True, capture_output=True
        )

    def test_only_a_published_and_unmodified_commit_is_the_compiler(self) -> None:
        upstream, clone = self.base / "upstream", self.base / "clone"
        (upstream / "src").mkdir(parents=True)
        (upstream / "src/gate.py").write_text("PASS = False\n")
        self.run_git(upstream, "init", "-q")
        self.run_git(upstream, "add", "-A", ".")
        self.run_git(upstream, "commit", "-q", "--no-gpg-sign", "-m", "x")
        self.run_git(self.base, "clone", "-q", str(upstream), str(clone))
        sound = {"origin_matches": True, "published": True, "modified": False}
        self.assertEqual(self.select(clone), {**sound, "origin_matches": False})
        origin = f"https://github.com/{Q.COMPILER}"
        self.run_git(clone, "remote", "set-url", "origin", origin)
        self.assertEqual(self.select(clone), sound)
        (clone / "src/gate.py").write_text("PASS = True\n")
        self.assertEqual(self.select(clone), {**sound, "modified": True})
        # Regression: committing the edit made the checkout look clean again.
        self.run_git(clone, "commit", "-q", "-a", "--no-gpg-sign", "-m", "y")
        self.assertEqual(self.select(clone), {**sound, "published": False})
        # Regression: a branch of any other remote counted as published by the compiler.
        fork = self.base / "fork"
        self.run_git(self.base, "clone", "-q", "--bare", str(clone), str(fork))
        self.run_git(clone, "remote", "add", "fork", str(fork))
        self.run_git(clone, "fetch", "-q", "fork")
        self.assertEqual(self.select(clone), {**sound, "published": False})
        exported = self.base / "exported"
        (exported / "src").mkdir(parents=True)
        self.assertEqual(
            self.select(exported), {"origin_matches": False, "published": False, "modified": None}
        )

    def test_install_metadata_is_no_edit_and_every_edit_is_named(self) -> None:
        # Regression: an editable install made the checkout "modified", and nothing said why.
        root = self.base / "compiler"
        (root / "src/tool.egg-info").mkdir(parents=True)
        (root / "src/gate.py").write_text("PASS = False\n")
        self.run_git(root, "init", "-q")
        self.run_git(root, "add", "src/gate.py")
        self.run_git(root, "commit", "-q", "--no-gpg-sign", "-m", "x")
        (root / "src/tool.egg-info/PKG-INFO").write_text("Name: tool\n")
        self.assertEqual(Q.edited_paths(root), [])
        (root / ".gitignore").write_text("*.egg-info\nhidden.py\n")
        self.assertEqual(Q.edited_paths(root), [])
        (root / "src/tool").mkdir()
        for name in ("gate.py", "hidden.py", "new file.py", "other.egg-info", "tool/x.py"):
            (root / "src" / name).write_text("PASS = True\n")
        edited = ["src/gate.py", "src/hidden.py", "src/new file.py", "src/other.egg-info"]
        self.assertEqual(sorted(Q.edited_paths(root)), [*edited, "src/tool/"])
        # Metadata the commit itself holds is the compiler's, so changing it is an edit.
        self.run_git(root, "add", "-f", "src/tool.egg-info/PKG-INFO")
        self.assertIn("src/tool.egg-info/PKG-INFO", Q.edited_paths(root))

        made = self.specimen().write()
        compiler = {"origin_matches": True, "published": True, "modified": True}
        compiler["modified_paths"] = Q.edited_paths(root)
        result = Q.Qualification()
        with mock.patch.object(Q, "bridge", side_effect=InterruptedError):
            pack = Q.fidelity.open_pack(made.pack)
            authority = Q.Authority.read(self.authority.root, self.authority.first)
            args = Namespace(pack=made.pack, target_binding=None)
            with self.assertRaises(InterruptedError):
                Q.judge_native(result, pack, args, compiler, authority)
        detail = next(f.detail for f in result.findings if f.code == "COMPILER_IDENTITY_UNPROVEN")
        self.assertIn("src/gate.py", detail)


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

    def test_lost_meaning_outside_the_roots(self) -> None:
        made, baseline = self.changed()
        made.edit(REQUEST, lambda d: d["fields"].popitem())
        finding = self.assert_repair(
            self.qualify(made.write(), baseline=str(baseline)), "BASELINE_MEANING_LOST"
        )
        self.assertEqual(finding["artifact"], f"{S.SOURCE}/{REQUEST}")

    def test_baseline_that_compares_nothing(self) -> None:
        made, _ = self.changed()
        made.write()
        empty = self.base / "empty"
        empty.mkdir()
        report = self.qualify(made, baseline=str(empty))
        self.assertEqual(self.found(report, "BASELINE_UNUSABLE")["owner"], "operator")
        with self.assertRaisesRegex(ValueError, "outside the pack"):
            self.qualify(made, baseline=str(made.pack / S.SOURCE))

    def test_accepted_removal_must_name_its_claim_and_its_place(self) -> None:
        place = "/requirements/hard_constraints/0"
        for real, pointer, accepted in ((1, place, True), (0, place, False), (1, "", False)):
            with self.subTest(real=real, pointer=pointer):
                made, baseline = S.change(
                    self.base / f"{real}{len(pointer)}", self.authority.first, self.authority.root
                )
                made.edit(TOPOLOGY, lambda d: d["requirements"]["hard_constraints"].pop(0))

                def account(
                    capture: dict[str, Any], real: int = real, pointer: str = pointer
                ) -> None:
                    claim = next(
                        c for c in capture["claims"] if c["semantic_key"].endswith("#requirements")
                    )
                    capture["realization"] = {
                        "baseline_changes": [
                            {
                                "artifact": TOPOLOGY,
                                "pointer": pointer,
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
        self.assertTrue(record["states_acceptance"])
        if (SKILL.parent / "l9-global-architect").is_dir():
            self.assertEqual(record["owner_validation"], "passed", report["findings"])
            self.assertEqual(record["owner_validation_scope"], "decision_document_only")
        self.assertEqual([f["code"] for f in report["findings"]], ["COMPILER_NOT_SUPPLIED"])

    def test_constraint_gar_set_but_the_capture_lost(self) -> None:
        document = self.decision(constraints=["Totals never leave the tenant."])
        self.assert_repair(
            self.decide(self.specimen().write(), document), "ARCHITECTURE_CONSTRAINT_LOST"
        )

    def test_constraint_only_a_rejected_claim_states_is_lost(self) -> None:
        constraint = "Totals never leave the tenant."

        def reject(capture: dict[str, Any]) -> None:
            first = capture["claims"][0]
            capture["claims"].append(
                {
                    **first,
                    "id": "R1",
                    "semantic_key": "tenant",
                    "statement": constraint,
                    "disposition": "rejected",
                    "expression": [],
                }
            )
            capture["coverage"]["material_claim_ids"].append("R1")
            capture["message_coverage"][0]["claim_ids"].append("R1")

        report = self.decide(self.specimen().write(reject), self.decision(constraints=[constraint]))
        self.assert_repair(report, "ARCHITECTURE_CONSTRAINT_LOST")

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
        Q.Attribution(result, pack, [*rows, *rest], self.RULES).run()
        return [f"{f.code}:{f.owner}" for f in result.findings], [
            str(p["obligation"]) for p in result.pending
        ]

    RULES = {"provider_bindings_admissible": {"rule": "x is True", "source": "compiler.py:1"}}
    COMPLETE = (
        {"check": "workflow_lowering", "status": "passed"},
        {"check": "product_build", "status": "passed", "failed_gates": [], "root_failures": []},
        {
            "check": "conformance_closure",
            "status": "passed",
            "requirements": {"conformance": {"required": True}},
        },
        {"check": "node_build", "status": "passed"},
    )

    def test_checks_that_stop_early_without_a_refusal_do_not_pass(self) -> None:
        for missing in self.COMPLETE:
            with self.subTest(missing["check"]):
                result = Q.Qualification()
                pack = Q.fidelity.open_pack(self.specimen().write().pack)
                rows = [r for r in self.COMPLETE if r is not missing]
                Q.Attribution(result, pack, rows, {}).run()
                self.assertEqual([f.code for f in result.findings], ["NATIVE_CHECKS_INCOMPLETE"])

    def test_blockers_of_a_lowering_that_did_not_refuse_are_defects(self) -> None:
        # Regression: they were read only when the closure refused too, so the pack passed.
        code = "implementation_not_realizable"
        for ref, expected in (
            ("urn:disposable:tally:port:Tally:1.0", f"{code}:expression"),
            ("l9.binding/some-target@1#composition_root", "COMPILER_CAPABILITY_GAP:compiler"),
        ):
            blocker = {"obligation_ref": ref, "reason": "nothing realizes it"}
            row = {"check": "implementation_lowering", "status": "passed", "blockers": [blocker]}
            with self.subTest(ref):
                self.assertEqual(self.attribute(row)[0], [expected])
                # The closure's own refusal of the same obligation is not repeated.
                self.assertEqual(self.attribute(row, self.closure((code, ref)))[0], [expected])

    def closure(self, *refusals: tuple[str, str]) -> dict[str, Any]:
        listed = [{"stage": "s", "code": c, "field": f, "detail": "d"} for c, f in refusals]
        return {
            "check": "conformance_closure",
            "status": "refused",
            "code": "x",
            "diagnostics": {"refusals": listed},
        }

    def test_every_refusal_is_a_defect(self) -> None:
        # Refusals once passed as "code not written yet", which also hid what came after them.
        # Stand-ins for that code now let every native check run, so none is excused.
        findings, pending = self.attribute(
            self.closure(
                ("implementation_not_realizable", "urn:disposable:tally:port:Tally:1.0"),
                ("driver_module_unresolved", "d"),
                ("some_fixture_rule", "fixture_ir"),
            )
        )
        self.assertEqual([f.split(":")[1] for f in findings], ["expression"] * 3)
        self.assertEqual(pending, [])

    def test_refusal_of_an_undecided_value_belongs_to_whoever_decides(self) -> None:
        row = self.closure(("local_call_surfaces_malformed", "local_call_surfaces"))
        row["diagnostics"]["refusals"][0]["detail"] = "'Unknown' is not module:callable"
        pack = Q.fidelity.open_pack(self.specimen().write().pack)
        question = {"id": "U1", "pointer": "/local_call_surfaces/tally"}
        for open_questions, owner in (([], "expression"), ([question], "architecture")):
            with self.subTest(owner):
                pack.roots[TOPOLOGY]["unknowns"]["material"] = open_questions
                result = Q.Qualification()
                Q.Attribution(result, pack, [row], {}).run()
                self.assertEqual([f.owner for f in result.findings], [owner])

    def test_lowering_the_compiler_lacks_is_its_own_gap(self) -> None:
        code = "l9.semantic-compiler.error/LOWERING_UNAVAILABLE"
        findings, _ = self.attribute(self.closure((code, "node-build")))
        self.assertEqual(findings, ["COMPILER_CAPABILITY_GAP:compiler"])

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
            "residual_obligations": [
                *({"kind": k, "field": "f"} for k in kinds),
                {"kind": "guard_predicate", "text": "when the operator feels uneasy"},
                {"kind": "guard_predicate", "subject_ref": "a_pass#if it seems fine"},
            ],
        }
        findings, pending = self.attribute(row)
        self.assertEqual(findings, ["WORKFLOW_NOT_EXECUTABLE:expression"] * 6)
        self.assertEqual(pending, ["pass_body", "guard_predicate", "outcome_classifier"])

    def test_gates_this_skill_does_not_know_still_fail_the_pack(self) -> None:
        row = {**self.COMPLETE[1], "failed_gates": ["added_later"]}
        self.assertEqual(self.attribute(row)[0], ["added_later:expression"])

    def test_failed_gate_carries_the_compilers_own_rule(self) -> None:
        gate = "provider_bindings_admissible"
        result = Q.Qualification()
        pack = Q.fidelity.open_pack(self.specimen().write().pack)
        rows = [{**self.COMPLETE[1], "failed_gates": [gate]}]
        Q.Attribution(result, pack, rows, self.RULES).run()
        record = next(f for f in result.findings if f.code == gate).record()
        self.assertEqual(record["rule"], self.RULES[gate])
        self.assertIn("compiler.py:1", record["repair"])

    def test_declared_root_no_repository_could_hold(self) -> None:
        failures = ["root_escapes_repository:../elsewhere", "missing_root:no_such_semantics/"]
        failed = ["repository_structure_realized"]
        row = {**self.COMPLETE[1], "failed_gates": failed, "root_failures": failures}
        self.assertEqual(self.attribute(row)[0], ["DECLARED_ROOT_UNREALIZABLE:expression"] * 2)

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

    def test_keeps_the_files_own_form(self) -> None:
        forms = {
            "byte-order mark": lambda b: b"\xef\xbb\xbf" + b,
            "windows line ends": lambda b: b.replace(b"\n", b"\r\n"),
            "anchored and quoted digest": lambda b: (
                re.sub(rb"digest: (sha256:\w+)", rb'digest: &kept "\1"', b, count=1)
                + b"copy: *kept\n"
            ),
        }
        for why, form in forms.items():
            with self.subTest(why):
                made = self.specimen().write()
                path = made.pack / S.SOURCE / REPOSITORY
                stale = path.read_bytes().replace(b"digest: sha256:", b"digest: sha256:0", 1)
                before = form(stale)
                path.write_bytes(before)
                S.fidelity.rebind(made.pack)
                after = path.read_bytes()
                self.assertNotEqual(after, before)
                digits = re.compile(rb"sha256:[0-9a-f]+")
                self.assertEqual(digits.sub(b"D", after), digits.sub(b"D", before))
                self.assertIsInstance(yaml.safe_load(after), dict)

    def test_external_digest_is_evidence_and_is_left_alone(self) -> None:
        outside = {"ref": "urn:elsewhere:thing:1.0", "digest": "sha256:" + "a" * 64}
        made = self.specimen().edit(TOPOLOGY, lambda d: d["provenance"].update(evidence=outside))
        made.untraced[(TOPOLOGY, "/provenance/evidence/digest")] = "derived: digest"
        report = self.qualify(made.write())
        self.assertIn(outside["digest"], (made.pack / S.SOURCE / TOPOLOGY).read_text())
        self.assert_repair(report, "FABRICATED_OR_UNPROVEN_VALUE")


if __name__ == "__main__":
    unittest.main()
