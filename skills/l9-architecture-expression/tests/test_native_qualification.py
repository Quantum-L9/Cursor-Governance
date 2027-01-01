"""Disposable specimens judged by a real Semantic Compiler.

Needs two checkouts and is skipped without them, because pull-request CI here never fetches
the compiler or the Foundation:

  L9_SEMANTIC_COMPILER_SRC   an unmodified Quantum-L9/l9-semantic-compiler-engine checkout
  L9_AUTHORITY_ROOT          a Quantum-L9/.github checkout holding the revision it pins

Run it against every compiler revision this skill is said to support. A capability one
revision lacks must surface as that compiler's gap; it is never a reason to pass.
"""

from __future__ import annotations

import importlib.util
import json
import os
import shutil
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
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


@unittest.skipUnless(
    COMPILER and AUTHORITY, "set L9_SEMANTIC_COMPILER_SRC and L9_AUTHORITY_ROOT to run"
)
class TestNativeQualification(unittest.TestCase):
    make: Any  # the specimens module, loaded from its path
    requirements: dict[str, Any]
    revision: str
    lowers_workflows: bool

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

    def qualify(self, made: Any, *options: str, **env: str) -> dict[str, Any]:
        command = [sys.executable, "-B", str(QUALIFIER), "qualify", str(made.pack)]
        command += ["--reference-donor", str(made.donor), *options]
        done = subprocess.run(command, capture_output=True, text=True, env={**os.environ, **env})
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
        # Code nobody wrote yet is listed, and was not allowed to stop the later checks.
        self.assertIn(
            "write src/disposable_tally_harness/driver.py::create_driver",
            [entry["obligation"] for entry in report["awaiting_realization"]],
        )
        self.assertIn(
            {"check": "conformance_closure", "status": "passed"},
            report["qualification"]["compiler_input_compatibility"]["checks"],
        )

    def test_block_the_compiler_never_reads_is_shown(self) -> None:
        made = self.specimen("node").edit(REPOSITORY, lambda d: d.update(house_rules={"a": "b"}))
        report = self.qualify(made.write())
        self.assert_sound(report, "QUALIFIED_FOR_COMPILATION")
        self.assertIn(
            {"root": "repository", "block": "house_rules"},
            report["for_review"]["blocks_the_compiler_never_reads"],
        )

    def test_dependency(self) -> None:
        self.assert_sound(
            self.qualify(self.specimen("dependency").write()), "QUALIFIED_FOR_COMPILATION"
        )

    def test_sources_written_as_json(self) -> None:
        # Regression (SKL-1): the compiler reads JSON, and this stage read the ids of YAML only.
        request, result = (f"contracts/Tally{part}.yaml" for part in ("Request", "Result"))
        for kind, names in (("node", (request, result)), ("dependency", (request, CASES))):
            with self.subTest(kind):
                made = getattr(self.make, kind)(self.base / kind, self.revision, Path(AUTHORITY))
                for name in names:
                    made.files[name.replace(".yaml", ".json")] = made.files.pop(name)

                def move(document: dict[str, Any], moved: tuple[str, ...] = names) -> None:
                    for group in document["source_surfaces"]["authoritative"].values():
                        for entry in group:
                            if entry["path"] in moved:
                                entry["path"] = entry["path"].replace(".yaml", ".json")

                made.edit(REPOSITORY, move)
                self.assert_sound(self.qualify(made.write()), "QUALIFIED_FOR_COMPILATION")

    def test_the_pinned_authority_decides_which_places_hold_a_symbol(self) -> None:
        fidelity = self.make.fidelity
        ledgers = fidelity.Authority.read(Path(AUTHORITY), self.revision).documents
        fixture = "tests/fixtures/synthetic_behavior_dependency/contracts/counter.bump.yaml"
        document = yaml.safe_load(Path(COMPILER, fixture).read_text(encoding="utf-8"))
        document["contract"]["statement"] = "unknown"
        places = [p for p, value in fidelity.leaves(document) if value == "unknown"]
        self.assertGreater(len(places), 1)
        for documents, expected in ((ledgers.values(), places[1:]), ((), [])):
            symbols = fidelity.Symbols([document], documents)
            found = [p for p in places if symbols.declares(document, p, "unknown")]
            self.assertEqual(found, expected)

    def test_the_pinned_authority_leaves_open_what_this_stage_reads_as_test_data(self) -> None:
        # The capture validator runs without an authority, so its three field names are checked here.
        def fields(node: Any) -> Any:
            for name, child in (node.get("properties") or {}).items():
                yield name, child
                yield from fields(child)
            yield from fields(node["items"]) if isinstance(node.get("items"), dict) else ()

        ledgers = self.make.fidelity.Authority.read(Path(AUTHORITY), self.revision).documents
        for name in ("fixture_ir", "fixture_ir_v2"):
            schema = ledgers[f"semantics/{name}.schema.yaml"]
            cases = schema["properties"]["fixture_cases"]
            found = [
                (n, c) for n, c in fields(cases) if n in ("request", "precondition", "operand")
            ]
            self.assertEqual({n for n, _ in found}, {"request", "precondition", "operand"})
            for field, shape in found:
                self.assertIn(shape, ({"type": "object"}, {"type": "any"}), field)
        rule = ledgers["semantics/product_topology.schema.yaml"]["product_file_resolution"]
        self.assertIn("properties.contracts.fields.behavior", rule["applies_to"])

    def test_governed_workflow_has_checks_but_no_product_target(self) -> None:
        report = self.qualify(self.specimen("workflow").write())
        self.assert_sound(report, "EXPRESSION_ONLY")
        # It cites contracts of a product that is not in this pack; a reader must confirm them.
        cited = [e["ref"] for e in report["for_review"]["references_no_ledger_registers"]]
        self.assertIn("urn:disposable:tally:TallyRequest:1.0", cited)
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
        # The compiler's own source says which fields count; a bare "false" helps nobody.
        self.assertIn("stale_topology_binding_policy", json.dumps(finding["rule"]))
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

    def test_unwritten_code_hides_no_later_defect(self) -> None:
        # Regression: the compiler stops at the first refusal. An unwritten harness control was
        # excused as "not written yet", and the broken fixture behind it was never reported.
        control = {
            "control_ref": "disposable.tally.control/clock",
            "kind": "clock",
            "contract_ref": "urn:disposable:tally:TallyRequest:1.0",
        }
        code = {"implementation_ref": "src/disposable_tally_harness/controls.py::clock"}

        def retarget(document: dict[str, Any]) -> None:
            document["interface_surface"]["harness_controls"].append(dict(control))
            assertion = document["fixture_cases"][0]["expect"]["assertions"][0]
            assertion["target"]["ref"] = "no_such_step"

        made = self.specimen("node").edit(CASES, retarget)
        made.edit(
            "conformance/harness-surface.yaml",
            lambda d: d["harness_controls"].append({**control, **code}),
        )
        report = self.qualify(made.write())
        self.assertIn("no_such_step", " ".join(f["detail"] for f in report["findings"]))
        self.assertEqual(report["outcome"], "REPAIR_REQUIRED")

    def test_declared_code_that_no_repository_could_hold(self) -> None:
        cases = {
            "a port outside the repository": (
                TOPOLOGY,
                lambda d: d["ports"]["inbound"][0].update(implementation_ref="../../x.py::Y"),
            ),
            "a port with no implementation": (
                TOPOLOGY,
                lambda d: d["ports"]["inbound"][0].pop("implementation_ref"),
            ),
            "a root outside the repository": (
                REPOSITORY,
                lambda d: d["repository_structure"].update(implementation_roots=["../../x/"]),
            ),
            "a semantic root that is not in the pack": (
                REPOSITORY,
                lambda d: d["repository_structure"].update(semantic_roots=["no_such_place/"]),
            ),
            "a driver outside the harness roots": (
                REPOSITORY,
                lambda d: d["repository_structure"].update(conformance_driver="nowhere:create"),
            ),
        }
        for why, (name, change) in cases.items():
            with self.subTest(why):
                made = self.make.node(self.base / why, self.revision, Path(AUTHORITY))
                report = self.qualify(made.edit(name, change).write())
                self.assertEqual(report["outcome"], "REPAIR_REQUIRED", report["findings"])
                said = " ".join(f["detail"] for f in report["findings"])
                self.assertNotIn("a realization blocker leaves no", said)

    def test_build_refusals_name_the_field(self) -> None:
        def extra(document: dict[str, Any]) -> None:
            surface = document["interfaces"]["public_programmatic_surfaces"][0]
            surface["effect_class"] = "pure"

        cases = {
            "node packaging": ("node", REPOSITORY, lambda d: d["packaging"].pop("build_system")),
            "dependency packaging": (
                "dependency",
                REPOSITORY,
                lambda d: d["packaging"].pop("requires_python"),
            ),
            "surface": ("dependency", TOPOLOGY, extra),
        }
        named = {
            "node packaging": "packaging.build_system",
            "dependency packaging": "requires_python",
            "surface": "effect_class",
        }
        for why, (kind, name, change) in cases.items():
            if kind == "dependency" and not self.lowers_workflows:
                continue  # this compiler cannot build a dependency; its gap is asserted elsewhere
            with self.subTest(why):
                made = getattr(self.make, kind)(self.base / why, self.revision, Path(AUTHORITY))
                report = self.qualify(made.edit(name, change).write())
                said = json.dumps([f["detail"] for f in report["findings"]])
                self.assertIn(named[why], said)
                self.assertEqual(report["outcome"], "REPAIR_REQUIRED")

    def test_open_question_is_the_only_thing_left_when_nothing_else_is_wrong(self) -> None:
        made = self.specimen("node")
        question = {"id": "U-LIMIT", "question": "Is there a limit?", "owner": "founder"}
        made.unknowns = [{**question, "blocking": True, "resolution_needed": "a decision"}]
        entry = {**question, "blocks": ["implementation_build"]}
        made.edit(TOPOLOGY, lambda d: d["unknowns"]["material"].append(entry))
        report = self.qualify(made.write())
        self.assertIn("implementation_build", self.requirements["stages_an_unknown_can_block"])
        self.assertEqual(
            {f["code"] for f in report["findings"] if f["owner"] != "compiler"},
            {"MATERIAL_UNKNOWN"},
        )
        self.assertEqual(report["outcome"], "BLOCKED_ON_OWNER")

    def test_callable_at_the_root_of_a_dependency_package(self) -> None:
        if not self.lowers_workflows:
            self.skipTest("this compiler cannot build a dependency; its gap is asserted elsewhere")
        made = self.specimen("dependency").edit(
            CASES, lambda d: d.update(local_call_surfaces={"tally": "disposable_tally:tally"})
        )
        report = self.qualify(made.write())
        self.assertEqual(
            [(f["code"], f["owner"]) for f in report["findings"]],
            [("PACKAGE_ROOT_CALLABLE_UNSUPPORTED", "foundation")],
        )

    def test_target_the_topology_declares_is_the_target_that_is_judged(self) -> None:
        wrong = {"target_binding_refs": ["l9.binding/python-dependency-package@1"]}
        made = self.specimen("node").edit(TOPOLOGY, lambda d: d.update(build=wrong)).write()
        self.assertEqual(self.qualify(made)["outcome"], "REPAIR_REQUIRED")
        for flag, code in (
            ("l9.binding/typo@1", "TARGET_BINDING_UNKNOWN"),
            ("l9.binding/python-gate-node@1", "TARGET_BINDING_CONTRADICTED"),
        ):
            with self.subTest(flag):
                found = self.qualify(made, "--target-binding", flag)["findings"]
                self.assertIn((code, "operator"), [(f["code"], f["owner"]) for f in found])

    def test_only_an_unmodified_checkout_of_the_compiler_can_qualify(self) -> None:
        made = self.specimen("node").write()
        exported, cloned = self.base / "exported", self.base / "cloned"
        shutil.copytree(Path(COMPILER, "src"), exported / "src")
        subprocess.run(["git", "clone", "-q", "--shared", COMPILER, str(cloned)], check=True)
        origin = "https://github.com/Quantum-L9/l9-semantic-compiler-engine.git"
        subprocess.run(
            ["git", "-C", str(cloned), "remote", "set-url", "origin", origin], check=True
        )
        self.assert_sound(
            self.qualify(made, "--compiler-root", str(cloned)), "QUALIFIED_FOR_COMPILATION"
        )
        with (cloned / "src/l9_semantic_compiler/product/compiler.py").open("a") as source:
            source.write("# edited\n")
        identity = ["-c", "user.name=t", "-c", "user.email=t@invalid"]
        commit = ["git", "-C", str(cloned), *identity, "commit", "-q", "-a", "--no-gpg-sign"]
        for state, root in (("exported", exported), ("edited", cloned), ("committed", cloned)):
            if state == "committed":
                subprocess.run([*commit, "-m", "an edit git status no longer shows"], check=True)
            with self.subTest(state):
                report = self.qualify(made, "--compiler-root", str(root))
                self.assertIn("COMPILER_IDENTITY_UNPROVEN", [f["code"] for f in report["findings"]])
                self.assertEqual(report["outcome"], "BLOCKED_ON_OWNER")

    def test_inherited_git_variables_do_not_redirect_the_checks(self) -> None:
        elsewhere = str(Path(AUTHORITY, ".git"))
        report = self.qualify(self.specimen("node").write(), GIT_DIR=elsewhere)
        self.assertEqual(report["compiler"], self.requirements["compiler"])
        self.assert_sound(report, "QUALIFIED_FOR_COMPILATION")

    def test_linked_folder_is_never_written_to(self) -> None:
        made = self.specimen("node").write()
        outside = self.base / "real-repository"
        outside.mkdir()
        (made.pack / self.make.SOURCE / "src").symlink_to(outside)
        self.assert_repair(made, "UNREADABLE_COMPILER_INPUT")
        self.assertEqual(list(outside.rglob("*")), [])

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

    def test_requirements_say_how_to_pass_every_gate_and_show_accepted_roots(self) -> None:
        for gate, stated in self.requirements["product_gates"].items():
            self.assertTrue(stated["rule"] and stated["source"], gate)
        self.assertIn("product_kind_resolved", self.requirements["product_gates"])
        self.assertIn("fixture_cases", self.requirements["compiler_notes"]["fixture_lowering"])
        examples = self.requirements["worked_examples"]
        self.assertLessEqual({"node", "dependency"}, {e["kind"] for e in examples})
        for example in examples:
            if "path" in example:
                self.assertTrue(Path(example["path"], TOPOLOGY).is_file())

    def test_authority_checkout_without_the_pinned_revision(self) -> None:
        empty = self.base / "empty"
        subprocess.run(["git", "init", "-q", str(empty)], check=True)
        report = self.qualify(self.specimen("node").write(), "--authority-root", str(empty))
        self.assertEqual({f["owner"] for f in report["findings"]}, {"operator"})
        self.assertEqual(report["outcome"], "BLOCKED_ON_OWNER")
        self.assertFalse(report["qualification"]["canonical_authority"]["verified"])
        self.assertFalse(report["qualification"]["compiler_input_compatibility"]["verified"])


if __name__ == "__main__":
    unittest.main()
