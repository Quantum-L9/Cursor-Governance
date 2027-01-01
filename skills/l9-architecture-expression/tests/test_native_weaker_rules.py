"""The pack's own test calls are asked whether they would notice a weaker rule.

Needs the two checkouts ``test_native_qualification.py`` names, and is skipped without them.
"""

from __future__ import annotations

import importlib.util
import sys
import unittest
from pathlib import Path
from typing import TYPE_CHECKING, Any

TESTS = Path(__file__).resolve().parent


def load(name: str, path: Path) -> Any:
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


C = load("l9_native_closure_tests", TESTS / "test_native_closure.py")
N = C.N
CASES = "conformance/fixture-cases.yaml"
LIMIT = ("/steps/1/guard/require", "le became lt")


def rules(document: dict[str, Any]) -> None:
    """At most ``limit`` entries for an open book, and a refusal says why in a nested value."""

    def read(name: str, sort: str) -> dict[str, Any]:
        known = {"sort": sort, "optional": False, "nullable": False}
        return {"name": name, "from": "request", "path": [name], **known}

    def outcome(ident: str, kind: str, **said: Any) -> dict[str, Any]:
        value = {"record": {"answer": {"record": said}}}
        code = {} if kind == "success" else {"reason_code": ident.upper()}
        return {"id": ident, "class": kind, "contract": "result", **code, "result": value}

    document.update(
        enums=[{"id": "state", "values": ["open", "closed"]}],
        inputs=[read("book", "state"), read("count", "int"), read("limit", "int")],
        ports=[],
        effects=[],
        invalid_input="invalid",
        steps=[
            {
                "guard": {
                    "require": {
                        "op": "eq",
                        "args": [{"var": "input.book"}, {"sym": "open", "sort": "state"}],
                    },
                    "otherwise": {"outcome": "closed"},
                }
            },
            {
                "guard": {
                    "require": {
                        "op": "le",
                        "args": [{"var": "input.count"}, {"var": "input.limit"}],
                    },
                    "otherwise": {"outcome": "too_many"},
                }
            },
        ],
        finish={"outcome": "taken"},
        outcomes=[
            outcome("taken", "success", level={"const": 2}),
            outcome("closed", "refusal", level={"const": 0}),
            outcome("too_many", "refusal", level={"const": 1}),
            outcome("invalid", "refusal", level={"const": 9}),
        ],
        idempotency={"mode": "none"},
        unresolved=[],
    )


def case(ident: str, law: str, request: Any, **wanted: Any) -> dict[str, Any]:
    step = {"id": "call", "operation": "tally", "request": request}
    return {
        "id": f"tally.{ident}",
        "disposition": "executable",
        "source_law_refs": [law],
        "given": {"steps": []},
        "when": {"mode": "sequence", "steps": [step]},
        "expect": {
            "observations": [],
            "assertions": [
                {
                    "id": path.replace(".", "_"),
                    "law_ref": law,
                    "target": {"kind": "step", "ref": "call", "path": path},
                    "predicate": "equals",
                    "operand": operand,
                }
                for path, operand in wanted.items()
            ],
        },
        "provenance": {"derived_from": "owner_authored_case"},
    }


SUM, REJECT = "TALLY-SUM-001", "TALLY-REJECT-001"


def asks(book: str, count: int | str, limit: int) -> dict[str, Any]:
    return {"book": book, "count": count, "limit": limit}


FEW = [
    case("few", SUM, asks("open", 2, 5), outcome="taken"),
    case("many", REJECT, asks("open", 9, 5), outcome="too_many"),
    case("closed", REJECT, asks("closed", 2, 5), outcome="closed"),
]
ALL = [
    case("limit", SUM, asks("open", 5, 5), outcome="taken", **{"value.answer.level": 2}),
    case(
        "many",
        REJECT,
        asks("open", 9, 5),
        **{"outcome": "too_many", "reason_code": "TOO_MANY", "value.answer.level": 1},
    ),
    case(
        "closed",
        REJECT,
        asks("closed", 2, 5),
        **{"outcome": "closed", "reason_code": "CLOSED", "value.answer.level": 0},
    ),
    case(
        "odd",
        REJECT,
        asks("open", "two", 5),
        **{"outcome": "invalid", "reason_code": "INVALID", "value.answer.level": 9},
    ),
]


if TYPE_CHECKING:
    from test_native_closure import NativeClosureCase
else:
    NativeClosureCase = C.NativeClosureCase


class WeakerCase(NativeClosureCase):
    def asked(self, cases: list[dict[str, Any]], change: Any = None) -> dict[str, Any]:
        def document(made: dict[str, Any]) -> None:
            rules(made)
            if change is not None:
                change(made)

        made = self.with_behavior(document, kind="dependency")
        topology = made.files[C.TOPOLOGY]
        (surface,) = self.make.fidelity.public_operations(topology)
        contract = surface["contract_ref"]
        made.files[C.BEHAVIOR]["contract"]["owner"] = topology["identity"]["semantic_owner"]
        made.files[C.BEHAVIOR]["operation"] = {
            "kind": "public_programmatic_surface",
            "ref": surface["id"],
            "request_contract_ref": contract,
            "result_contract_ref": contract,
        }
        # The target whose operations are generated from their contracts.
        topology["build"] = {"target_binding_refs": ["l9.binding/python-dependency-package@2"]}
        for port in topology["ports"]["inbound"]:
            port.pop("implementation_ref", None)
        made.files[CASES]["fixture_cases"] = cases
        self.report = self.qualify(made.write())
        self.assertEqual(self.report["findings"], [])
        self.assertEqual(self.report["outcome"], "QUALIFIED_FOR_COMPILATION")
        found: dict[str, Any] = self.report["weakened_rules"]
        return found

    def missed(self, found: dict[str, Any]) -> set[tuple[str, str]]:
        (row,) = found["operations"]
        self.assertEqual(row["state"], "checked", row)
        return {(c["pointer"], c["change"]) for c in row["not_noticed"]}


for inherited in [name for name in dir(C.NativeClosureCase) if name.startswith("test_")]:
    setattr(WeakerCase, inherited, None)


class TestWeakerRules(WeakerCase):
    def test_a_moved_limit_is_noticed_only_by_a_call_at_the_limit(self) -> None:
        found = self.asked(FEW)
        missed = self.missed(found)
        self.assertIn(LIMIT, missed)
        self.assertFalse(found["every_change_was_noticed"])
        listed = self.report["for_review"]["weaker_rules_no_call_notices"]
        self.assertEqual({(c["pointer"], c["change"]) for c in listed}, missed)
        # Nobody asked for the nested answer, so a changed one is not noticed either.
        self.assertIn(("/outcomes/0/result/record/answer/record/level/const", "answers 3"), missed)

        found = self.asked(ALL)
        self.assertEqual(self.missed(found), set())
        self.assertTrue(found["every_change_was_noticed"])

    def test_a_limit_inside_an_answer_is_a_rule_too(self) -> None:
        # F2553-1: the same comparison as in a guard, handed out as a member of the answer.
        rule = ("/outcomes/0/result/record/answer/record/allowed", "lt became le")

        def answers_it(document: dict[str, Any]) -> None:
            below = {"op": "lt", "args": [{"var": "input.count"}, {"var": "input.limit"}]}
            answer = document["outcomes"][0]["result"]["record"]["answer"]["record"]
            answer["allowed"] = below

        below = case("below", SUM, asks("open", 2, 5), **{"value.answer.allowed": True})
        found = self.asked([*ALL, below], answers_it)
        self.assertEqual(self.missed(found), {rule})
        self.assertFalse(found["every_change_was_noticed"])
        level = case("at", SUM, asks("open", 5, 5), **{"value.answer.allowed": False})
        found = self.asked([*ALL, below, level], answers_it)
        self.assertEqual(self.missed(found), set())
        self.assertTrue(found["every_change_was_noticed"])

    def test_each_other_change_is_missed_without_its_call(self) -> None:
        for without, missed in {
            "closed": ("/steps/0", "guard removed"),
            "many": ("/steps/1", "guard removed"),
            "odd": ("/invalid_input", "ends in another outcome than invalid"),
        }.items():
            with self.subTest(without):
                left = [c for c in ALL if c["id"] != f"tally.{without}"]
                self.assertIn(missed, self.missed(self.asked(left)))

    def test_what_makes_no_difference_stands_apart_with_its_proof(self) -> None:
        def twice(document: dict[str, Any]) -> None:
            document["steps"].append(document["steps"][1])

        (row,) = self.asked(ALL, twice)["operations"]
        self.assertEqual(
            [(c["pointer"], c["proof"]) for c in row["no_difference"]],
            [("/steps/2", "an earlier guard already required exactly this")],
        )
        # The repeated guard moved by one is a real change; that nobody can see it is not proven.
        self.assertNotIn("/steps/2", {c["pointer"] for c in row["not_noticed"]})

    def test_a_contract_that_fails_its_own_calls_is_void(self) -> None:
        wrong = [*ALL, case("wrong", SUM, asks("open", 1, 5), outcome="closed")]
        found = self.asked(wrong)
        (row,) = found["operations"]
        self.assertEqual((row["state"], row["cases_that_fail"]), ("void", ["tally.wrong"]))
        self.assertFalse(found["every_change_was_noticed"])
        self.assertNotIn("weaker_rules_no_call_notices", self.report["for_review"])

    def test_an_operation_with_a_port_is_named_and_not_asked(self) -> None:
        made = self.make.dependency_with_behavior(
            self.base / "port", self.revision, Path(N.AUTHORITY)
        )
        found = self.qualify(made.write())["weakened_rules"]
        self.assertEqual(
            {row["operation"] for row in found["not_checked"]}, {"record_loan", "read_back_loan"}
        )
        self.assertTrue(all("port" in row["reason"] for row in found["not_checked"]))
        self.assertFalse(found["every_change_was_noticed"])

    def test_without_final_conformance_nothing_is_answered(self) -> None:
        # Regression: the compiler builds no test call then, and the whole report was lost.
        made = self.make.node(self.base / "off", self.revision, Path(N.AUTHORITY))
        made.files[C.TOPOLOGY]["conformance"]["final_conformance_required"] = False
        report = self.qualify(made.write())
        self.assertIn("ACCEPTANCE_NOT_REQUIRED", {f["code"] for f in report["findings"]})
        self.assertEqual(list(report["weakened_rules"]), ["not_answered"])


if __name__ == "__main__":
    unittest.main()
