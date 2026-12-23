"""Disposable specimens judged by a real Semantic Compiler.

Needs two checkouts and is skipped without them, because pull-request CI here never fetches
the compiler or the Foundation:

  L9_SEMANTIC_COMPILER_SRC   a Quantum-L9/l9-semantic-compiler-engine checkout
  L9_AUTHORITY_ROOT          a Quantum-L9/.github checkout holding the revision it pins

Run it against every compiler revision this skill is said to support. A capability one
revision lacks must surface as that compiler's gap; it is never a reason to pass.
"""

from __future__ import annotations

import importlib.util
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from typing import Any

import yaml

TESTS = Path(__file__).resolve().parent
QUALIFIER = TESTS.parent / "scripts" / "qualify_compiler_input.py"
COMPILER = os.environ.get("L9_SEMANTIC_COMPILER_SRC", "")
AUTHORITY = os.environ.get("L9_AUTHORITY_ROOT", "")
TOPOLOGY, REPOSITORY = "product-topology.yaml", "repository-spec.yaml"
WORKFLOW, CASES = "workflow-spec.yaml", "conformance/fixture-cases.yaml"
sys.dont_write_bytecode = True


def specimens() -> Any:
    spec = importlib.util.spec_from_file_location("l9_native_specimens", TESTS / "specimens.py")
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


@unittest.skipUnless(
    COMPILER and AUTHORITY, "set L9_SEMANTIC_COMPILER_SRC and L9_AUTHORITY_ROOT to run"
)
class TestNativeQualification(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.make = specimens()
        done = subprocess.run(
            [sys.executable, "-B", str(QUALIFIER), "requirements"], capture_output=True, text=True
        )
        assert done.returncode == 0, done.stdout + done.stderr
        cls.requirements = json.loads(done.stdout)
        cls.revision = cls.requirements["compiler"]["authority_revision"]
        cls.lowers_workflows = any(Path(COMPILER, "src").rglob("workflow_lowering.py"))

    def setUp(self) -> None:
        scratch = tempfile.TemporaryDirectory()
        self.addCleanup(scratch.cleanup)
        self.base = Path(scratch.name)

    def specimen(self, kind: str) -> Any:
        return getattr(self.make, kind)(self.base, self.revision, Path(AUTHORITY))

    def qualify(self, made: Any, *options: str) -> dict[str, Any]:
        command = [sys.executable, "-B", str(QUALIFIER), "qualify", str(made.pack)]
        command += ["--reference-donor", str(made.donor), *options]
        done = subprocess.run(command, capture_output=True, text=True)
        self.assertTrue(done.stdout, done.stderr)
        report: dict[str, Any] = json.loads(done.stdout)
        codes = {"REPAIR_REQUIRED": 2, "BLOCKED_ON_OWNER": 3, "NOT_RUN": 3}
        self.assertEqual(done.returncode, codes.get(report["outcome"], 0))
        return report

    def assert_sound(self, report: dict[str, Any], outcome: str) -> None:
        """Nothing to repair, and anything left over is a named gap of this compiler."""
        self.assertEqual(
            {f["owner"] for f in report["findings"]} - {"compiler"}, set(), report["findings"]
        )
        self.assertEqual(report["outcome"], "BLOCKED_ON_OWNER" if report["findings"] else outcome)
        if self.lowers_workflows:
            self.assertEqual(report["findings"], [])

    def assert_repair(self, made: Any, code: str, *options: str) -> dict[str, Any]:
        report = self.qualify(made, *options)
        found = [f for f in report["findings"] if f["code"] == code]
        self.assertTrue(found, [(f["code"], f["detail"]) for f in report["findings"]])
        self.assertEqual({f["owner"] for f in found}, {"expression"})
        self.assertEqual(report["outcome"], "REPAIR_REQUIRED")
        self.assertFalse(report["qualification"]["compiler_input_compatibility"]["verified"])
        return found[0]

    def test_node(self) -> None:
        report = self.qualify(self.specimen("node").write())
        self.assert_sound(report, "QUALIFIED_FOR_COMPILATION")
        self.assertTrue(report["awaiting_realization"])

    def test_dependency(self) -> None:
        self.assert_sound(
            self.qualify(self.specimen("dependency").write()), "QUALIFIED_FOR_COMPILATION"
        )

    def test_governed_workflow_has_checks_but_no_product_target(self) -> None:
        report = self.qualify(self.specimen("workflow").write())
        self.assert_sound(report, "EXPRESSION_ONLY")
        self.assertFalse(report["qualification"]["compiler_input_compatibility"]["applicable"])

    def test_concept(self) -> None:
        self.assert_sound(self.qualify(self.specimen("concept").write()), "EXPRESSION_ONLY")

    def test_change_to_an_existing_product(self) -> None:
        made, baseline = self.specimen("change")
        report = self.qualify(made.write(), "--baseline", str(baseline))
        self.assert_sound(report, "QUALIFIED_FOR_COMPILATION")

    def test_incomplete_root_passes_the_capture_and_fails_here(self) -> None:
        made = self.specimen("node")
        made.files = {TOPOLOGY: {"schema": "l9.product-topology/v1", "product": {"kind": "node"}}}
        report = self.qualify(made.write())
        donor = report["qualification"]["donor_fidelity"]
        self.assertEqual(donor["capture_status"], "MECHANICALLY_CHECKED")
        self.assert_repair(made, "l9.semantic-compiler.error/INVALID_SPEC")

    def test_invalid_schema_identity(self) -> None:
        for name in (TOPOLOGY, REPOSITORY, WORKFLOW):
            with self.subTest(name):
                made = getattr(self.make, "node")(self.base / name, self.revision, Path(AUTHORITY))
                made.edit(name, lambda d: d.update(schema="l9.invented/v9"))
                self.assert_repair(made.write(), "l9.semantic-compiler.error/INVALID_SPEC")

    def test_broken_cross_file_digest(self) -> None:
        made = self.specimen("node").write()
        path = made.pack / self.make.SOURCE / TOPOLOGY
        path.write_text(path.read_text().replace("Sum the whole-number", "Sum any"))
        finding = self.assert_repair(made, "product_topology_exact_binding_current")
        self.assertEqual(finding["artifact"], f"{self.make.SOURCE}/{REPOSITORY}")
        self.make.fidelity.rebind(made.pack)
        self.assert_sound(self.qualify(made), "QUALIFIED_FOR_COMPILATION")

    def test_incompatible_product_classification(self) -> None:
        made = self.specimen("node").edit(
            TOPOLOGY, lambda d: d["product"].update(kind="dependency")
        )
        self.assert_repair(made.write(), "product_kind_resolved")

    def test_unregistered_archetype(self) -> None:
        ref = "l9.node-archetype/invented@1"
        made = self.specimen("node").edit(
            TOPOLOGY, lambda d: d["product"].update(archetype_ref=ref)
        )
        self.assert_repair(made.write(), "product_archetype_resolved")

    def test_missing_acceptance_fixtures(self) -> None:
        made = self.specimen("node").edit(
            TOPOLOGY, lambda d: d["conformance"].pop("fixture_case_refs")
        )
        self.assert_repair(made.write(), "fixture_case_documents_not_one")

    def test_acceptance_switched_off(self) -> None:
        off = {"final_conformance_required": False}
        made = self.specimen("node").edit(TOPOLOGY, lambda d: d["conformance"].update(off))
        self.assert_repair(made.write(), "ACCEPTANCE_NOT_REQUIRED")

    def test_case_that_cites_no_declared_law(self) -> None:
        # The case id starts with the operation id: attribution must not match on substrings.
        made = self.specimen("node").edit(
            CASES, lambda d: d["fixture_cases"][0].update(source_law_refs=["TALLY-GHOST-001"])
        )
        self.assertTrue(made.files[CASES]["fixture_cases"][0]["id"].startswith("tally.sum"))
        self.assert_repair(
            made.write(),
            "every_source_law_ref_resolves_to_exactly_one_law_index_entry_with_source_provenance",
        )

    def test_harness_code_may_be_missing_but_its_contract_may_not(self) -> None:
        control = {
            "control_ref": "disposable.tally.control/clock",
            "kind": "clock",
            "contract_ref": "urn:disposable:tally:TallyRequest:1.0",
            "implementation_ref": "src/disposable_tally_harness/controls.py::clock",
        }

        def add(document: dict[str, Any], **change: Any) -> None:
            document["harness_controls"].append({**control, **change})

        surface = "conformance/harness-surface.yaml"
        derived = {k: control[k] for k in ("control_ref", "kind", "contract_ref")}
        for change, sound in (({}, True), ({"kind": "invented"}, False)):
            with self.subTest(sound=sound):
                made = self.make.node(self.base / str(sound), self.revision, Path(AUTHORITY))
                made.edit(surface, lambda d, c=change: add(d, **c))
                made.edit(
                    CASES,
                    lambda d, c=change: d["interface_surface"]["harness_controls"].append(
                        {**derived, **c}
                    ),
                )
                report = self.qualify(made.write())
                owners = {f["owner"] for f in report["findings"]}
                self.assertEqual("expression" not in owners, sound, report["findings"])

    def test_malformed_value_the_compiler_cannot_refuse_is_still_caught(self) -> None:
        made = self.specimen("node").edit(TOPOLOGY, lambda d: d.update(conformance=None))
        report = self.qualify(made.write())
        self.assertEqual(report["outcome"], "REPAIR_REQUIRED")

    def test_prose_masquerading_as_a_workflow(self) -> None:
        def talk(document: dict[str, Any]) -> None:
            for step in document["passes"]:
                step["produces"] = "Whatever the service sensibly returns."

        report = self.qualify(self.specimen("node").edit(WORKFLOW, talk).write())
        findings = [f for f in report["findings"] if f["artifact"].endswith(WORKFLOW)]
        owner = "expression" if self.lowers_workflows else "compiler"
        self.assertEqual({f["owner"] for f in findings}, {owner})
        self.assertFalse(report["qualification"]["compiler_input_compatibility"]["verified"])

    def test_failure_that_leads_nowhere(self) -> None:
        if not self.lowers_workflows:
            self.skipTest("this compiler does not lower workflows; its gap is asserted elsewhere")
        made = self.specimen("node").edit(WORKFLOW, lambda d: d.update(transitions={}))
        self.assert_repair(made.write(), "WORKFLOW_NOT_EXECUTABLE")

    def test_requirements_are_the_owners_bytes_not_a_copy(self) -> None:
        done = subprocess.run(
            [
                "git",
                "-C",
                AUTHORITY,
                "show",
                f"{self.revision}:semantics/product_topology.schema.yaml",
            ],
            capture_output=True,
            check=True,
        )
        owned = yaml.safe_load(done.stdout)
        given = self.requirements["schemas"][owned["artifact_id"]]
        self.assertEqual(given["required"], owned["required"])
        self.assertEqual(given["properties"], json.loads(json.dumps(owned["properties"])))

    def test_authority_checkout_without_the_pinned_revision(self) -> None:
        empty = self.base / "empty"
        subprocess.run(["git", "init", "-q", str(empty)], check=True)
        report = self.qualify(self.specimen("node").write(), "--authority-root", str(empty))
        self.assertEqual(report["outcome"], "REPAIR_REQUIRED")
        self.assertFalse(report["qualification"]["canonical_authority"]["verified"])
        self.assertFalse(report["qualification"]["compiler_input_compatibility"]["verified"])


if __name__ == "__main__":
    unittest.main()
