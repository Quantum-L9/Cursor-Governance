"""What an author is shown before writing is what the compiler then asks for.

Needs the two checkouts ``test_native_qualification.py`` names, and is skipped without them.
"""

from __future__ import annotations

import importlib.util
import json
import subprocess
import sys
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Any

import yaml

TESTS = Path(__file__).resolve().parent


def load(name: str, path: Path) -> Any:
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


C = load("l9_native_closure_tests", TESTS / "test_native_closure.py")
N = C.N
TOPOLOGY, REPOSITORY = N.TOPOLOGY, N.REPOSITORY
sys.path.insert(0, str(TESTS.parent / "scripts"))
import birth_questions  # noqa: E402
import native_requirements as native  # noqa: E402
import qualify_compiler_input as qualifier  # noqa: E402


def said(*args: str) -> tuple[int, dict[str, Any]]:
    done = subprocess.run(
        [sys.executable, "-B", str(N.QUALIFIER), *args], capture_output=True, text=True
    )
    return done.returncode, json.loads(done.stdout)


@unittest.skipUnless(
    N.COMPILER and N.AUTHORITY, "set L9_SEMANTIC_COMPILER_SRC and L9_AUTHORITY_ROOT to run"
)
class RequirementsCase(C.NativeClosureCase):
    @classmethod
    def setUpClass(cls) -> None:
        super().setUpClass()
        if not cls.judges_behavior:
            raise unittest.SkipTest("this compiler judges no behavior contract")


for inherited in [name for name in dir(C.NativeClosureCase) if name.startswith("test_")]:
    setattr(RequirementsCase, inherited, None)


class TestContractsBeforeWriting(RequirementsCase):
    def check(self, text: str) -> tuple[int, dict[str, Any]]:
        draft = self.base / "draft.yaml"
        draft.write_text(text, encoding="utf-8")
        return said("check-contract", str(draft))

    def test_both_grammars_are_shown_whole_and_from_their_owner(self) -> None:
        for schema, (file, _) in native.GRAMMARS.items():
            with self.subTest(schema):
                done = subprocess.run(
                    ["git", "-C", N.AUTHORITY, "show", f"{self.revision}:semantics/{file}"],
                    capture_output=True,
                    check=True,
                )
                owned = json.loads(json.dumps(yaml.safe_load(done.stdout)))
                shown = self.requirements["contracts"][schema]
                self.assertEqual(list(shown["rules"]), sorted(owned["semantic_rules"]))
                for section in ("required", "properties"):
                    self.assertEqual(shown["grammar"][section], owned[section])
                self.assertTrue(shown["examples"])

    def test_every_example_is_what_the_compiler_says_it_is(self) -> None:
        self.assertEqual(self.requirements["examples_not_confirmed"], [])
        shown = [
            example
            for grammar in self.requirements["contracts"].values()
            for example in grammar["examples"]
        ]
        kept = {p.name for p in native.EXAMPLES.glob("*.yaml")} - {"mistakes.yaml"}
        self.assertEqual({e["name"] for e in shown}, kept)
        for example in shown:
            code, verdict = self.check(example["document"])
            self.assertEqual((code, verdict["violations"]), (0, []), example["name"])
            left = bool(yaml.safe_load(example["document"]).get("unresolved"))
            structural = verdict["schema"] == native.bridge.STRUCTURE
            self.assertEqual("note" in verdict, left and structural, example["name"])
            for mistake in example["mistakes"]:
                with self.subTest(mistake["id"]):
                    code, verdict = self.check(native.mistaken(example["document"], mistake))
                    causes = [v for v in verdict["violations"] if not v.get("follows_from")]
                    self.assertEqual(code, 2)
                    self.assertEqual({v["rule"] for v in causes}, {mistake["rule"]})

    def test_the_rules_authors_met_have_an_example(self) -> None:
        examples = self.requirements["contracts"][native.bridge.BEHAVIOR]["examples"]
        broken = [m["rule"] for e in examples for m in e["mistakes"]]
        rules = self.requirements["contracts"][native.bridge.BEHAVIOR]["rules"]
        self.assertLessEqual(set(broken), set(rules))
        # Missing and superfluous are two mistakes against one rule.
        self.assertEqual(broken.count(next(r for r in rules if r.startswith("undigestible"))), 2)

    def test_an_example_the_compiler_does_not_confirm_is_named_and_not_shown(self) -> None:
        class Refusing:
            compiler_error = ValueError
            rules = {schema: {"semantic_rules": []} for schema in native.GRAMMARS}

            def offered(self, schema: str) -> None:
                return None

            def verdict(self, raw: bytes, name: str) -> dict[str, Any]:
                schema = native.bridge.Contracts.schema_named(raw)
                row = {"rule": "another", "path": "$", "detail": "x"}
                return {"schema": schema, "accepted": False, "violations": [row]}

        found = native.contracts(Refusing(), Path(N.COMPILER))
        self.assertIn("signal.yaml", found["examples_not_confirmed"])
        self.assertIn("digest-without-its-refusal", found["examples_not_confirmed"])
        self.assertEqual([g["examples"] for g in found["contracts"].values()], [[], []])

    def test_a_draft_is_judged_without_a_pack(self) -> None:
        code, verdict = self.check(yaml.safe_dump(C.behavior()))
        self.assertEqual((code, verdict["accepted"]), (0, True))
        self.assertTrue(verdict["topology_entry"]["digest"].startswith("sha256:"))
        code, verdict = self.check("schema: l9.behavior-contract/v1\nsteps: 1\nsteps: 2\n")
        self.assertEqual((code, verdict["accepted"]), (2, False))
        code, verdict = self.check("a: b\n")
        self.assertEqual((code, verdict["outcome"]), (3, "NOT_RUN"))

    def test_the_sections_that_name_the_topology_are_those_of_its_schema(self) -> None:
        schemas = self.requirements["schemas"]
        owned = {name: set(schemas[name]["properties"]) - {"schema"} for name in schemas}
        topology = next(v for v in owned.values() if "distribution" in v)
        repository = next(v for v in owned.values() if "repository_structure" in v)
        # Both files can have `deployment`. The compiler reads the block l9.node-deployment/v1 from the
        # RepositorySpec only (declared_deployment in node_deploy.py), so its questions belong there.
        self.assertIn("deployment", topology)
        self.assertEqual(birth_questions.IN_TOPOLOGY, topology - {"deployment"})
        self.assertFalse(birth_questions.IN_TOPOLOGY & repository)

    def test_the_canonical_block_is_accepted_as_printed(self) -> None:
        made = self.specimen("node")
        block = self.requirements["capture_canonical"]
        report = self.qualify(made.write(lambda capture: capture.update(canonical=block)))
        self.assert_sound(report, "QUALIFIED_FOR_COMPILATION")


class TestRequiredByTheCompiler(RequirementsCase):
    """The list for a kind, held against verdicts the list was not made from."""

    asked: dict[str, dict[str, Any]] = {}
    BEHAVIOR = "dependency_with_behavior"
    GENERATES = "l9.binding/python-dependency-package@2"

    @classmethod
    def shown(cls, kind: str) -> dict[str, Any]:
        if kind not in cls.asked:
            target = ["--target-binding", cls.GENERATES] if kind == cls.BEHAVIOR else []
            code, found = said("requirements", "--kind", kind.partition("_")[0], *target)
            assert code == 0, found
            cls.asked[kind] = found["required_by_the_compiler"]
        return cls.asked[kind]

    def refused(self, kind: str, name: str, pointer: str) -> bool:
        """The verdict of a whole qualification on a new product without that field."""
        with tempfile.TemporaryDirectory() as scratch:
            made = getattr(self.make, kind)(Path(scratch), self.revision, Path(N.AUTHORITY))
            made.files[name] = native.without(made.files[name], pointer)
            report = self.qualify(made.write())
            return any(f.get("basis") == "native" for f in report["findings"])

    def held_against(self, kind: str) -> None:
        shown = self.shown(kind)
        self.assertTrue(shown["asked"], shown)
        needed = [(n, p, True) for n, f in shown["refused_when_missing"].items() for p in f]
        free = [(n, p, False) for n, f in shown["accepted_without"].items() for p in f]
        # Accepted, and the workflow then leads nowhere or leaves a rule to somebody.
        left = [
            (name, pointer, bool(set(kinds) & set(qualifier.WORKFLOW_DEFECTS)))
            for name, fields in shown["residual_when_missing"].items()
            for pointer, kinds in fields.items()
        ]
        self.assertGreater(min(len(needed), len(free)), 40)
        # The specimen's own writer needs these, so without them there is no pack to ask about.
        written = [
            e for e in needed if e[1].split("/")[1] not in ("schema", "product", "interfaces")
        ]
        sample = written[::14] + free[::9] + left[::2]
        with ThreadPoolExecutor(4) as pool:
            verdicts = list(pool.map(lambda e: self.refused(kind, *e[:2]), sample))
        self.assertEqual(verdicts, [expected for *_, expected in sample], sample)

    def test_node(self) -> None:
        self.held_against("node")

    def test_dependency(self) -> None:
        self.held_against("dependency")

    def test_dependency_whose_operations_are_generated(self) -> None:
        self.held_against(self.BEHAVIOR)

    def test_the_target_decides_what_is_required(self) -> None:
        bound, generated = (self.shown(k) for k in ("dependency", self.BEHAVIOR))
        self.assertEqual(generated["target_binding"], self.GENERATES)
        surface = "/interfaces/public_programmatic_surfaces/0/behavior_contract_ref"
        implementation = "/ports/inbound/0/implementation_ref"
        self.assertIn(surface, generated["refused_when_missing"][TOPOLOGY])
        self.assertIn(implementation, bound["refused_when_missing"][TOPOLOGY])
        self.assertNotIn(implementation, generated["refused_when_missing"][TOPOLOGY])

    def test_what_qualification_needs_is_not_called_free(self) -> None:
        # The compiler accepts a product without acceptance; this skill's own rule does not.
        needed = self.shown("dependency")["refused_when_missing"][TOPOLOGY]
        self.assertIn("/conformance/final_conformance_required", needed)

    def test_the_kinds_differ_where_the_compiler_differs(self) -> None:
        node, dependency = (self.shown(k)["refused_when_missing"] for k in ("node", "dependency"))
        driver = "/repository_structure/conformance_driver"
        self.assertIn(driver, node[REPOSITORY])
        self.assertNotIn(driver, dependency[REPOSITORY])

    def test_a_kind_without_an_example_says_so(self) -> None:
        code, found = said("requirements", "--kind", "service")
        self.assertEqual(code, 0)
        self.assertFalse(found["required_by_the_compiler"]["asked"])
        self.assertIn("--example", found["required_by_the_compiler"]["repair"])

    def test_an_example_the_compiler_refuses_answers_nothing(self) -> None:
        made = self.specimen("dependency")
        made.edit(TOPOLOGY, lambda d: d["requirements"].update(hard_constraints=[]))
        root = made.write().pack / self.make.SOURCE
        _, found = said("requirements", "--kind", "dependency", "--example", str(root))
        answer = found["required_by_the_compiler"]
        self.assertFalse(answer["asked"])
        self.assertIn("gate hard_requirements_resolved", answer["example_is_refused_for"])


class TestBirthNeedsAreAsked(RequirementsCase):
    NAMED = {"commands.validate", "distribution.artifact_forms", "mission.summary"}

    def questions(self, report: dict[str, Any]) -> set[str]:
        self.assertTrue(report["birth"]["asked"])
        return {q["field"] for q in report["birth"]["questions"]}

    def test_open_needs_are_questions_and_no_findings(self) -> None:
        for kind in ("node", "dependency"):
            with self.subTest(kind):
                made = getattr(self.make, kind)(self.base / kind, self.revision, Path(N.AUTHORITY))
                before = self.bytes_of(made.write().pack)
                report = self.qualify(made)
                self.assertLessEqual(self.NAMED, self.questions(report))
                self.assert_sound(report, "QUALIFIED_FOR_COMPILATION")
                self.assertEqual(self.bytes_of(made.pack), before)

    @staticmethod
    def bytes_of(pack: Path) -> dict[str, bytes]:
        return {str(p): p.read_bytes() for p in sorted(pack.rglob("*")) if p.is_file()}

    def test_a_declared_need_is_not_asked_again(self) -> None:
        for kind in ("node", "dependency"):
            with self.subTest(kind):
                made = getattr(self.make, kind)(self.base / kind, self.revision, Path(N.AUTHORITY))
                made.edit(REPOSITORY, lambda d: d.update(commands={"validate": "python -m pytest"}))
                made.edit(REPOSITORY, lambda d: d.update(mission={"summary": "Adds numbers."}))
                open_now = self.questions(self.qualify(made.write()))
                self.assertEqual(open_now & self.NAMED, {"distribution.artifact_forms"})

    def test_declared_with_nothing_declared_is_asked_about(self) -> None:
        made = self.specimen("node")
        made.edit(REPOSITORY, lambda d: d.update(projection_compilation={"status": "declared"}))
        report = self.qualify(made.write())
        self.assertIn("projection_compilation.outputs", self.questions(report))
        plain = self.questions(self.qualify(self.make.node(self.base / "p", self.revision).write()))
        self.assertNotIn("projection_compilation.outputs", plain)


if __name__ == "__main__":
    unittest.main()
