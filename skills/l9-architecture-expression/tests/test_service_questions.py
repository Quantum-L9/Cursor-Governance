"""The compiler's list for a service: each open entry reaches whoever can settle it, and none twice."""

from __future__ import annotations

import sys
import unittest
from pathlib import Path
from typing import Any

SKILL = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(SKILL / "scripts"))

from birth_questions import NOT_DEFINED, open_questions  # noqa: E402

PRODUCT = "the product"


def missing(name: str, field: str, detail: str, owner: str = PRODUCT) -> dict[str, str]:
    given = {"requirement": name, "verdict": "missing", "field": field}
    return {**given, "detail": detail, "owner": owner}


def undecided(name: str, question: str, owner: str) -> dict[str, str]:
    given = {"requirement": name, "verdict": "not_decidable"}
    return {**given, "question": question, "owner": owner}


MODEL = missing("independent_runtime", "deployment.model", "is None, and the rule asks for one")
MODES = missing("declared_operated_endpoint", "consumption.public_entry_modes", "none is declared")
NO_BUILD = "no ProductManifest was built"
GATES = [missing(name, "product-build", NO_BUILD) for name in ("kind_resolved", "gaps_empty")]
CLOSURE = missing("cases_are_resolved", "conformance/closure.json", "no closure was built")
README = missing("package.birth_artifact", "README.md", "the birth package does not carry it")
ROLE = missing("package.birth.unknown", "repository.role", "no role", "Quantum-L9/.github")
TARGET = missing("package.birth.unknown", "deployment.target", "no target", "Quantum-L9/l9-deploy")
PORT = missing("package.unresolved_realization", "clock", "not realized", "Quantum-L9/Core")
RELEASE = undecided("release_admission", "whether the release is admitted", "Quantum-L9/.github")
SHOWN = {"requirement": "conformance_classes", "verdict": "fulfilled", "evidence": "core, runtime"}


class TestServiceQuestions(unittest.TestCase):
    def found(self, *entries: dict[str, Any], **birth: Any) -> dict[str, Any]:
        own = [e for e in entries if str(e["requirement"]).startswith("package.")]
        service = {
            "schema": "l9.semantic-compiler.service-requirements/v1",
            "requirements": [e for e in entries if e not in own],
            "birth_requirements_of_this_compiler": own,
            "not_applicable": [{"requirements": ["receipt_support"], "reason": "no effect"}],
        }
        return open_questions({"requirements": {}, "refusals": [], "service": service, **birth})

    def test_a_missing_declaration_is_a_question_and_does_not_follow_from_another(self) -> None:
        found = self.found(MODES, MODEL, ROLE, TARGET)
        self.assertEqual(
            {q["field"]: (q["artifact"], q["for"], q["needed_for"]) for q in found["questions"]},
            {
                "consumption.public_entry_modes": (
                    "product-topology.yaml",
                    "architecture",
                    ["declared_operated_endpoint"],
                ),
                "deployment.model": (
                    "product-topology.yaml",
                    "architecture",
                    ["independent_runtime"],
                ),
                "deployment.target": (
                    "repository-spec.yaml",
                    "Quantum-L9/l9-deploy",
                    ["package.birth.unknown"],
                ),
                "repository.role": (
                    "repository-spec.yaml",
                    "foundation",
                    ["package.birth.unknown"],
                ),
            },
        )
        self.assertEqual(found["follows_from_them"], [])

    def test_what_a_build_would_show_follows_and_is_said_once(self) -> None:
        found = self.found(*GATES, CLOSURE, README)
        self.assertEqual(found["questions"], [])
        self.assertEqual(
            [(f["field"], f["needed_for"]) for f in found["follows_from_them"]],
            [
                ("product-build", ["kind_resolved", "gaps_empty"]),
                ("conformance/closure.json", ["cases_are_resolved"]),
                ("README.md", ["package.birth_artifact"]),
            ],
        )

    def test_what_no_field_settles_keeps_the_compilers_question_and_owner(self) -> None:
        found = self.found(RELEASE, PORT)
        self.assertEqual(
            [(r["question"], r["for"]) for r in found["no_field_settles_them"]],
            [
                ("whether the release is admitted", "Quantum-L9/.github"),
                ("clock: not realized", "Quantum-L9/Core"),
            ],
        )
        self.assertEqual((found["questions"], found["follows_from_them"]), ([], []))

    def test_every_entry_is_counted_and_what_asks_nothing_is_named(self) -> None:
        said = self.found(SHOWN, MODEL, RELEASE, README)["service_requirements"]
        self.assertEqual(said["counts"], {"fulfilled": 1, "missing": 2, "not_decidable": 1})
        self.assertEqual(said["not_applicable"][0]["requirements"], ["receipt_support"])

    def test_the_refusals_that_repeat_the_list_are_not_read_again(self) -> None:
        again = [
            {"code": "service_requirement_missing", "field": "deployment.model", "detail": "again"},
            {"code": "service_requirement_not_decidable", "field": "release_admission"},
            {"code": NOT_DEFINED, "field": "--birth-ready", "detail": "no rule says when"},
            {"code": "x.birth.unknown", "field": "commands.validate", "detail": "no command"},
        ]
        found = self.found(MODEL, refusals=again)
        asked = {q["field"]: q["compiler_says"] for q in found["questions"]}
        self.assertEqual(
            asked, {"deployment.model": [MODEL["detail"]], "commands.validate": ["no command"]}
        )
        self.assertEqual(found["follows_from_them"], [])
        self.assertEqual(found["no_strict_birth_for_this_kind"], ["no rule says when"])

    def test_another_kind_has_no_such_list(self) -> None:
        need = {"code": "service_requirement_missing", "field": "x", "detail": "y"}
        for given in (None, True, {"schema": "l9.birth-ready/v1", "requirements": [MODEL]}):
            with self.subTest(given=given):
                birth = {"requirements": {}, "refusals": [need], "service": given}
                self.no_list(open_questions(birth))

    def no_list(self, found: dict[str, Any]) -> None:
        self.assertEqual(found["follows_from_them"], [{"field": "x", "compiler_says": "y"}])
        self.assertNotIn("service_requirements", found)
        self.assertNotIn("no_field_settles_them", found)


if __name__ == "__main__":
    unittest.main()
