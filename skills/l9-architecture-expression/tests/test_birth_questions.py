"""What a birth still needs reaches its author as questions, and never as an answer."""

from __future__ import annotations

import sys
import unittest
from pathlib import Path
from typing import Any

SKILL = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(SKILL / "scripts"))

import birth_questions  # noqa: E402
import expression_fidelity as fidelity  # noqa: E402
import native_requirements as native  # noqa: E402
import qualify_compiler_input as qualifier  # noqa: E402
import yaml  # noqa: E402
from birth_questions import open_questions  # noqa: E402


def unknown(field: str, detail: str, kind: str = "node") -> dict[str, str]:
    code = f"{kind}.birth.unknown"
    return {"stage": "birth_ready", "code": code, "field": field, "detail": detail}


VALIDATE = unknown("commands.validate", "no validation command is declared")
FORMS = unknown(
    "distribution.artifact_forms", "the ProductTopology declares no distribution.artifact_forms"
)
MISSION = unknown("mission.summary", "the RepositorySpec declares no mission summary")


class TestBirthQuestions(unittest.TestCase):
    def asked(self, *refusals: dict[str, Any], **requirements: Any) -> dict[str, dict[str, Any]]:
        found = open_questions({"requirements": requirements, "refusals": list(refusals)})
        return {q["field"]: q for q in found["questions"]}

    def test_each_open_need_is_one_question_with_its_place_and_the_compilers_words(self) -> None:
        asked = self.asked(VALIDATE, FORMS, MISSION)
        self.assertEqual(
            {field: (q["artifact"], q["pointer"]) for field, q in asked.items()},
            {
                "commands.validate": ("repository-spec.yaml", "/commands/validate"),
                "distribution.artifact_forms": (
                    "product-topology.yaml",
                    "/distribution/artifact_forms",
                ),
                "mission.summary": ("repository-spec.yaml", "/mission/summary"),
            },
        )
        for field, question in asked.items():
            self.assertTrue(question["question"].endswith("?"), field)
            self.assertTrue(question["compiler_says"], field)

    def test_an_answer_the_compiler_does_not_know_is_asked_about_where_it_stands(self) -> None:
        """Audit F2530-1. ``artifact_forms: [wheel]`` in the topology sends its author elsewhere.

        The compiler reads the field from the ProductTopology only, and names that file only while
        nothing is declared. Moved to the RepositorySpec, the answer counts as not given.
        """
        for said in (
            "declares wheel, which names no declared ecosystem",
            "holds a non-string entry",
        ):
            with self.subTest(said):
                field = "distribution.artifact_forms"
                asked = self.asked(unknown(field, f"{field} {said}"))
                self.assertEqual(asked[field]["artifact"], "product-topology.yaml")

    def test_the_field_names_the_file_whatever_the_compiler_says(self) -> None:
        for field in set(birth_questions.WORDED) | {"repository.role", "packaging.requires_python"}:
            section = field.partition(".")[0]
            file = "product-topology.yaml" if section in ("conformance", "distribution") else None
            for said in (
                "the ProductTopology lacks it",
                "the RepositorySpec lacks it",
                "it is odd",
            ):
                with self.subTest(field=field, said=said):
                    asked = self.asked(unknown(field, said))[field]
                    self.assertEqual(asked["artifact"], file or "repository-spec.yaml")

    def test_the_deployment_block_is_asked_about_in_the_repository_spec(self) -> None:
        """Audit F2530-2. Both files have a section of this name, and the compiler reads this one.

        ``node_deploy.py`` takes the ``l9.node-deployment/v1`` block from the RepositorySpec only.
        """
        said = (
            "the RepositorySpec declares no deployment (l9.node-deployment/v1) block, so owner_team "
            "and secrets_project_slug are undetermined"
        )
        for field in ("deployment", "deployment.owner_team"):
            with self.subTest(field):
                asked = self.asked(unknown(field, said))
                self.assertEqual(asked[field]["artifact"], "repository-spec.yaml")

    def test_a_question_carries_no_answer(self) -> None:
        for question in self.asked(VALIDATE, FORMS, MISSION).values():
            keys = {"field", "artifact", "pointer", "question", "for", "compiler_says"}
            self.assertEqual(set(question), keys | {"needed_for"})

    def test_what_the_compiler_does_not_miss_is_not_asked(self) -> None:
        self.assertEqual(set(self.asked(MISSION)), {"mission.summary"})
        self.assertEqual(self.asked(), {})

    def test_one_need_stated_twice_is_asked_once(self) -> None:
        again = unknown("commands.validate", "the RepositorySpec declares no validation command")
        package = {"unknowns": [{"field": "commands.validate", "reason": "x", "blocks": "Repo.mk"}]}
        asked = self.asked(VALIDATE, again, conformance={"birth_package": package})
        (question,) = asked.values()
        self.assertEqual(len(question["compiler_says"]), 3)
        self.assertEqual(question["needed_for"], ["Repo.mk"])

    def test_a_need_no_product_decides_goes_to_its_owner(self) -> None:
        role = unknown("repository.role", "no admitted record determines a repository role")
        asked = self.asked(role, MISSION)
        self.assertEqual(asked["repository.role"]["for"], "foundation")
        self.assertEqual(asked["mission.summary"]["for"], "architecture")

    def test_what_only_follows_is_no_question(self) -> None:
        artifact = {"code": "node.birth_artifact", "field": "Repo.mk", "detail": "not carried"}
        found = open_questions({"requirements": {}, "refusals": [VALIDATE, artifact]})
        self.assertEqual([q["field"] for q in found["questions"]], ["commands.validate"])
        self.assertEqual([f["field"] for f in found["follows_from_them"]], ["Repo.mk"])

    def test_requirements_leave_questions_open_without_a_refusal(self) -> None:
        asked = self.asked(
            birth_class={"unknown": {"field": "repository.birth_class", "reason": "no rule"}},
            conformance={
                "admission_candidates": [
                    {"profile_ref": "a", "unknown": None},
                    {"profile_ref": None, "unknown": {"kind": "k", "reason": "no profile"}},
                ]
            },
        )
        self.assertEqual(set(asked), {"repository.birth_class", "conformance.profile_refs"})

    def test_a_kind_without_a_strict_birth_is_said_and_not_asked(self) -> None:
        refused = {"code": "birth_ready_not_defined_for_product_kind", "field": "--birth-ready"}
        found = open_questions({"requirements": {}, "refusals": [{**refused, "detail": "none"}]})
        self.assertEqual(found["questions"], [])
        self.assertEqual(found["no_strict_birth_for_this_kind"], ["none"])

    def test_declared_without_an_output_is_asked_about(self) -> None:
        detail = "RepositorySpec projection_compilation has status declared and declares no output"
        asked = self.asked(
            {"stage": "projection", "field": "projection_compilation.outputs", "detail": detail}
        )
        self.assertIn("none", asked["projection_compilation.outputs"]["question"])

    def test_a_product_that_was_not_asked_about_is_not_reported_as_complete(self) -> None:
        self.assertFalse(qualifier.Qualification().birth["asked"])


class TestExamplesAndFields(unittest.TestCase):
    """The parts that need no compiler. The verdicts are in ``test_native_requirements.py``."""

    def test_every_mistake_changes_a_valid_example_that_exists(self) -> None:
        texts = {p.name: p.read_text("utf-8") for p in native.EXAMPLES.glob("*.yaml")}
        mistakes = yaml.safe_load(texts.pop("mistakes.yaml"))["mistakes"]
        self.assertEqual(len({m["id"] for m in mistakes}), len(mistakes))
        for mistake in mistakes:
            with self.subTest(mistake["id"]):
                text = texts[mistake["example"]]
                self.assertNotEqual(native.mistaken(text, mistake), text)
                self.assertTrue(mistake["what"] and mistake["rule"])

    def test_a_mistake_that_no_longer_fits_its_example_is_an_error(self) -> None:
        mistake = {"id": "x", "change": [{"find": "a", "replace": "b"}]}
        for text in ("", "a a"):
            with self.assertRaises(ValueError):
                native.mistaken(text, mistake)

    def test_every_field_is_asked_about_and_left_out_alone(self) -> None:
        document = {"a": {"b/c": 1, "d": [{"e": 2}, {"f": 3}]}, "g": []}
        pointers = list(native.fields(document))
        self.assertEqual(pointers, ["/a", "/a/b~1c", "/a/d", "/a/d/0/e", "/g"])
        self.assertEqual(native.without(document, "/a/b~1c")["a"], {"d": [{"e": 2}, {"f": 3}]})
        self.assertEqual(native.without(document, "/a/d/0/e")["a"]["d"], [{}, {"f": 3}])
        self.assertIn("b/c", document["a"])

    def test_refusals_name_causes_and_not_what_repeats_them(self) -> None:
        failed = "l9.semantic-compiler.error/UNSATISFIED_PRECONDITION"
        closure = {"stage": "implementation", "code": failed, "field": "x", "detail": "gate"}

        class Checks:
            rows = [
                {"check": "product_build", "status": "passed", "failed_gates": ["g"]},
                {"check": "lowering", "status": "refused", "code": failed, "detail": "gate"},
                {"check": "closure", "status": "refused", "diagnostics": {"refusals": [closure]}},
            ]

        self.assertEqual(native.refusals(Checks), ["gate g"])
        Checks.rows = Checks.rows[2:]
        self.assertEqual(native.refusals(Checks), ["x: gate"])

    def test_reasons_are_short_and_keep_the_only_one(self) -> None:
        restated = "gate source_product_topology_valid"
        self.assertEqual(qualifier.reasons([restated, "gate g"]), ["gate g"])
        self.assertEqual(qualifier.reasons([restated]), [restated])
        self.assertLess(len(qualifier.reasons(["x" * 900])[0]), 260)

    def test_what_a_contract_leaves_open_is_called_by_its_name(self) -> None:
        for schema, entry, expected in (
            ("l9.structural-requirements-ir/v1", {"id": "due_day"}, "structural contract"),
            ("l9.behavior-contract/v1", {"obligation": "due_day"}, "behavior contract"),
            ("another/v1", {"id": "due_day"}, "acceptance document"),
        ):
            said = fidelity.unresolved({"schema": schema, "unresolved": [entry]})
            self.assertEqual(said, f"the {expected} lists unresolved items: due_day")
        self.assertEqual(
            fidelity.unresolved({"unresolved": ["free text"]}),
            "the acceptance document lists unresolved items",
        )


if __name__ == "__main__":
    unittest.main()
