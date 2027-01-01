"""Audit of SKILL-E5 (F2553-1 to F2553-4): what the new report says must be true of every contract.

No compiler is needed: each test asks the module that decides.
"""

from __future__ import annotations

import copy
import sys
import unittest
from pathlib import Path
from typing import Any
from unittest import mock

TESTS = Path(__file__).resolve().parent
SKILL = TESTS.parent
sys.path.insert(0, str(SKILL / "scripts"))

import evidence_groups as groups  # noqa: E402
import weakened_rules as weaker  # noqa: E402
from birth_questions import open_questions  # noqa: E402

COUNT, LIMIT = {"var": "input.count"}, {"var": "input.limit"}


def contract(answer: dict[str, Any], *steps: dict[str, Any], more: int = 0) -> dict[str, Any]:
    plain = {"record": {"n": {"const": 1}}}
    ends = [("ok", "success", answer), ("odd", "refusal", plain)]
    ends += [(f"no_{n}", "refusal", plain) for n in range(more)]
    return {
        "invalid_input": "odd",
        "ports": [],
        "steps": list(steps),
        "finish": {"outcome": "ok"},
        "effects": [],
        "outcomes": [{"id": i, "class": c, "result": copy.deepcopy(r)} for i, c, r in ends],
    }


class TestRulesInAnAnswer(unittest.TestCase):
    """F2553-1. An answer may hold an expression (``values.purpose`` of the behavior contract schema)."""

    def changed(self, answer: dict[str, Any]) -> set[tuple[str, str]]:
        return {
            (place, what)
            for place, what, _, _ in weaker.changes(contract(answer))
            if place.startswith("/outcomes/0/")
        }

    def test_a_limit_in_an_answer_is_moved_too(self) -> None:
        limit: dict[str, Any] = {"op": "le", "args": [COUNT, LIMIT]}
        pick = {"op": "ite", "args": [limit, {"const": 1}, {"const": 2}]}
        for why, answer in {
            "a member": {"record": {"allowed": limit}},
            "the whole answer": limit,
            "the condition of a choice": {"record": {"level": pick}},
        }.items():
            with self.subTest(why):
                self.assertIn("le became lt", {what for _, what in self.changed(answer)})

    def test_a_written_enum_word_of_an_answer_is_changed_too(self) -> None:
        answer = {"record": {"state": {"sym": "open", "sort": "state"}}}
        self.assertTrue(self.changed(answer), "no change touches the written word of this answer")


class TestBoundOfOneRun(unittest.TestCase):
    """F2553-2. The bound is on the characters of changed contracts, so it must bound them."""

    def test_no_more_contracts_are_written_than_the_run_may_ask(self) -> None:
        guards = 40
        steps = [
            {
                "guard": {
                    "require": {"op": "ne", "args": [COUNT, {"const": number}]},
                    "otherwise": {"outcome": f"no_{number}"},
                }
            }
            for number in range(guards)
        ]
        document = contract({"record": {"n": {"const": 0}}}, *steps, more=guards)

        class Judge:
            """A compiler that accepts every contract; only the unchanged one meets the case."""

            behavior = mock.Mock(callable_parameters=lambda document: ["request"])

            def operation(self, made: dict[str, Any]) -> dict[str, Any]:
                return made

            def first_valid(self, made: Any) -> Any:
                return next(iter(made))

            def steps(self, case: dict[str, Any]) -> list[dict[str, Any]]:
                return [{"operation": "one"}]

            def holds(self, case: Any, operations: dict[str, Any], form: str) -> bool:
                return operations["one"] is document

        written = mock.Mock(side_effect=weaker.replaced)
        with mock.patch.object(weaker, "replaced", written):
            found = weaker.asked(Judge(), {"one": document}, [{"id": "c"}])
        (row,) = found["operations"]
        self.assertEqual((row["noticed"], row["not_asked"]), (row["changes"], 0))
        # Every change was asked with the first contract offered, so one for each is enough.
        self.assertLessEqual(written.call_count, 2 * row["changes"])


class TestGateIsNoDeclaration(unittest.TestCase):
    """F2553-3. Compiler 0.27.0 names a gate outside its admitted list ``resolved_manifest_gate:x``."""

    def test_a_gate_of_the_manifest_is_asked_of_nobody(self) -> None:
        entry = {
            "requirement": "product.unresolved",
            "verdict": "missing",
            "field": "resolved_manifest_gate:product_topology_schema_valid",
            "detail": "the ProductManifest is not resolved; a build does not discharge it",
            "owner": "the product",
        }
        service = {
            "schema": "l9.semantic-compiler.service-requirements/v1",
            "requirements": [],
            "birth_requirements_of_this_compiler": [entry],
            "not_applicable": [],
        }
        found = open_questions({"requirements": {}, "refusals": [], "service": service})
        self.assertEqual(found["questions"], [])
        named = [n for row in found["follows_from_them"] for n in row["needed_for"]]
        self.assertEqual(named, ["product.unresolved"])


class TestOddCaseKeepsTheReport(unittest.TestCase):
    """F2553-4. A wrong key in one test call is a row to read, and no reason to lose the report."""

    def test_a_key_of_digits_in_a_case(self) -> None:
        fixtures = {
            "schema": groups.FIXTURES + "v2",
            "fixture_cases": [{"id": "a", "source_law_refs": ["L-1"], "5": "a word"}],
        }
        laws = {"schema": "x/v1", "invariants": [{"id": "L-1"}]}
        data = groups.TestData({"cases.yaml": fixtures, "laws.yaml": laws}, set())
        kind, _, why = data.judged("cases.yaml", "/fixture_cases/0/5", "a word")
        self.assertEqual(kind, "decision")
        self.assertTrue(why)


if __name__ == "__main__":
    unittest.main()
