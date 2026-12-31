"""Which places can make ``unknown`` a symbol, asked of the rule itself (audit F2482-1).

``test_interpretation.py`` asks the same through whole packs. Each group here holds the place that
declares something beside places that only look like it.
"""

from __future__ import annotations

import sys
import unittest
from pathlib import Path
from typing import Any

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

from declared_symbols import Symbols  # noqa: E402

CHOICE = ["calm", "unknown"]
BEHAVIOR = {
    "schema": "l9.behavior-contract/v1",
    "operation": {"ref": "op"},
    "enums": [{"id": "mood", "values": CHOICE}],
    "inputs": [{"name": "mood", "from": "request", "path": ["mood"], "sort": "mood"}],
    "outcomes": [{"id": "undecided", "class": "unknown"}],
    "notes": {"values": CHOICE},
}
LEDGERS = [
    {"properties": {"schema": {"const": "l9.product-topology/v1"}}},
    {"properties": {"schema": {"const": "l9.workflow-spec/v1"}}},
]


def owned(**content: Any) -> dict[str, Any]:
    return {"schema": "disposable/record@1", "id": "urn:disposable:record:1.0", **content}


class TestDeclaringPlaces(unittest.TestCase):
    def declares(self, document: Any, pointer: str) -> bool:
        return Symbols([BEHAVIOR, document], LEDGERS).declares(document, pointer, "unknown")

    def judge(self, cases: dict[str, tuple[Any, str, bool]]) -> None:
        for why, (document, pointer, expected) in cases.items():
            with self.subTest(why):
                self.assertIs(self.declares(document, pointer), expected)

    def test_lists(self) -> None:
        typed = {"mood": {"type": "string", "values": CHOICE}}
        schema = {"$schema": "https://json-schema.org/draft/2020-12/schema"}
        at = "/fields/mood/values/1"
        self.judge(
            {
                "the enums of a behavior contract": (BEHAVIOR, "/enums/0/values/1", True),
                "another list of a behavior contract": (BEHAVIOR, "/notes/values/1", False),
                "a typed field of a product contract": (owned(fields=typed), at, True),
                "a list beside no type": (
                    owned(fields={"mood": {"values": CHOICE}}),
                    at,
                    False,
                ),
                "a product file that names no contract": ({"fields": typed}, at, False),
                "a typed field in a kind the authority governs": (
                    {**owned(fields=typed), "schema": "l9.workflow-spec/v1"},
                    at,
                    False,
                ),
                "a JSON Schema": (
                    {**schema, "properties": {"mood": {"enum": CHOICE}}},
                    "/properties/mood/enum/1",
                    True,
                ),
                "example data of a JSON Schema": (
                    {**schema, "examples": [{"enum": CHOICE}]},
                    "/examples/0/enum/1",
                    False,
                ),
            }
        )

    def test_outcome_classes(self) -> None:
        restated = {"outcomes": {"undecided": {"class": "unknown"}}}
        self.judge(
            {
                "a product contract": (owned(**restated), "/outcomes/undecided/class", True),
                "a file that names no contract": (restated, "/outcomes/undecided/class", False),
                "a name that is no text": (
                    owned(outcomes=[{"id": ["undecided"], "class": "unknown"}]),
                    "/outcomes/0/class",
                    False,
                ),
            }
        )

    def test_states(self) -> None:
        machine = {
            "states": {"calm": {}, "unknown": {}},
            "initial_state": "unknown",
            "terminal_states": {"success": ["calm", "unknown"]},
        }
        workflow = {
            "schema": "l9.workflow-spec/v1",
            "state_machine": machine,
            "transitions": {"t": {"from": "unknown", "note": {"from": "unknown"}}},
            "passes": [{"from_state": "unknown", "inputs": {"to_state": "unknown"}}],
            "context": {"initial_state": "unknown", "terminal_states": {"a": ["unknown"]}},
        }
        expected = {
            "/state_machine/initial_state": True,
            "/state_machine/terminal_states/success/1": True,
            "/transitions/t/from": True,
            "/transitions/t/note/from": False,
            "/passes/0/from_state": True,
            "/passes/0/inputs/to_state": False,
            "/context/initial_state": False,
            "/context/terminal_states/a/0": False,
        }
        self.judge({p: (workflow, p, answer) for p, answer in expected.items()})

    def test_test_values(self) -> None:
        def fixture(cases: Any) -> dict[str, Any]:
            return {"schema": "l9.fixture-ir/v1", "fixture_cases": cases}

        step = {"id": "s", "operation": "op", "request": {"mood": "unknown", "other": "unknown"}}
        sound = fixture([{"when": {"steps": [step]}}])
        at = "/fixture_cases/0/when/steps/0/request"
        self.judge(
            {
                "a field the operation enumerates": (sound, f"{at}/mood", True),
                "a field it does not": (sound, f"{at}/other", False),
                "cases by name": (
                    fixture({"one": {"when": step}}),
                    "/fixture_cases/one/when/request/mood",
                    False,
                ),
                "assertions by name": (
                    fixture([{"expect": {"assertions": {"one": {"operand": "unknown"}}}}]),
                    "/fixture_cases/0/expect/assertions/one/operand",
                    False,
                ),
                "a case that is a word": (fixture(["unknown"]), "/fixture_cases/0", False),
            }
        )


if __name__ == "__main__":
    unittest.main()
