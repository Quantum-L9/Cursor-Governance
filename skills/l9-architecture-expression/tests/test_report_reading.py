"""A person can read the report of a large pack, no row is lost, and nothing unusual is hidden."""

from __future__ import annotations

import copy
import importlib.util
import json
import sys
import tempfile
import unittest
from collections.abc import Iterator
from pathlib import Path
from typing import Any
from unittest import mock

TESTS = Path(__file__).resolve().parent


def load(name: str, path: Path) -> Any:
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


T = load("l9_expression_qualification_tests_for_reading", TESTS / "test_qualification.py")
Q, S = T.Q, T.S
import evidence_groups as groups  # noqa: E402
import weakened_rules as weaker  # noqa: E402

CASES = "conformance/fixture-cases.yaml"
OLD, NEW = "values_absent_from_their_evidence", "values_to_compare_with_their_claims"
MORE = 400


class TestGroups(unittest.TestCase):
    """SX-9, on the real rows of a pack. No compiler is needed to trace a value."""

    def rows(
        self, more: int = 0, change: Any = None
    ) -> tuple[list[dict[str, Any]], list[dict[str, Any]], list[dict[str, Any]]]:
        with tempfile.TemporaryDirectory() as scratch:
            made = S.dependency(Path(scratch), "0" * 40)
            cases = made.files[CASES]["fixture_cases"]
            for number in range(more):
                case = copy.deepcopy(cases[0])
                case["id"] = f"tally.more_{number}"
                case["when"]["steps"][0]["request"] = {"entries": [number, 1]}
                case["expect"]["assertions"][0]["operand"] = number + 1
                cases.append(case)
            if change is not None:
                change(cases)
            made.write()
            pack = Q.fidelity.open_pack(made.pack)
            review = Q.fidelity.Review()
            Q.fidelity.check_decisions(pack, None, None, review)
            lines = Q.group_rows(pack, review)
        return review.items[OLD], review.items[NEW], lines

    def test_no_row_is_lost_and_one_unexplained_value_among_many_calls_is_seen(self) -> None:
        def hide(cases: list[dict[str, Any]]) -> None:
            cases[200]["when"]["steps"][0]["request"]["priority"] = 7

        _, few, _ = self.rows()
        rows, many, lines = self.rows(MORE, hide)
        self.assertGreater(len(rows), 6000)
        kept = [json.dumps(line["row"], sort_keys=True) for line in lines]
        self.assertEqual(sorted(kept), sorted(json.dumps(row, sort_keys=True) for row in rows))
        held: dict[str, list[dict[str, Any]]] = {}
        for line in lines:
            held.setdefault(line["group"], []).append(line["row"])
        self.assertEqual(
            {g["group"]: g["rows"] for g in many}, {k: len(v) for k, v in held.items()}
        )
        for group in many:
            self.assertIn(group["group"], group["find"])
            self.assertEqual({r["artifact"] for r in held[group["group"]]}, {group["artifact"]})
            claims = {tuple(r["claims"]) for r in held[group["group"]]}
            self.assertEqual(claims, {tuple(group["claims"])})
        self.assertEqual([g for g in few if "why" in g], [])
        (hidden,) = [g for g in many if "why" in g]
        self.assertEqual(hidden["why"], "no contract and no law names its field")
        place = "/fixture_cases/200/when/steps/0/request/priority"
        self.assertEqual(hidden["examples"], [{"pointer": place, "value": 7}])
        many.remove(hidden)
        self.assertEqual(len(many), len(few))
        self.assertLess(len(json.dumps(many)) - len(json.dumps(few)), 200)

    def test_what_explains_no_test_value(self) -> None:
        def step(case: dict[str, Any]) -> dict[str, Any]:
            made: dict[str, Any] = case["when"]["steps"][0]
            return made

        def wanted(case: dict[str, Any]) -> dict[str, Any]:
            made: dict[str, Any] = case["expect"]["assertions"][0]
            return made

        changes = [
            ("its case cites no law", lambda c: c.update(source_law_refs=[])),
            (
                "its case cites a law that no document of the pack declares",
                lambda c: c.update(source_law_refs=["TALLY-GHOST-001"]),
            ),
            ("no interface declares this operation", lambda c: step(c).update(operation="ghost")),
            (
                "no contract and no law names its field",
                lambda c: wanted(c)["target"].update(path="value.ghost"),
            ),
            (
                "no contract and no law names this expected word",
                lambda c: wanted(c).update(operand="a word nobody declared"),
            ),
            ("it is no part of a test call that is known here", lambda c: c.update(budget=3)),
        ]

        def spoil(cases: list[dict[str, Any]]) -> None:
            for number, (_, change) in enumerate(changes, start=2):
                change(cases[number])

        _, found, lines = self.rows(len(changes), spoil)
        reasons = {g["group"]: g["why"] for g in found if "why" in g}
        said: dict[str, set[str]] = {}
        for line in lines:
            if line["group"] in reasons:
                case = line["row"]["pointer"].split("/")[2]
                said.setdefault(case, set()).add(reasons[line["group"]])
        wanted_reasons = {str(n): {why} for n, (why, _) in enumerate(changes, start=2)}
        self.assertEqual(said, wanted_reasons)

    def test_a_value_outside_the_test_calls_is_a_decision(self) -> None:
        data = groups.TestData({"a.yaml": {"schema": "x/v1", "n": 1}}, set())
        self.assertEqual(data.judged("a.yaml", "/n", 1), ("decision", [], None))

    def test_the_printed_report_leaves_out_only_what_it_says_where_to_find(self) -> None:
        _, found, _ = self.rows(3)
        empty = [{"artifact": "c", "pointer": f"/fixture_cases/{n}/given/steps"} for n in range(9)]
        empty.append({"artifact": "c", "pointer": "/unresolved"})
        said = {"kind": "fixture_case", "operations": ["tally"], "execution": "not_run"}
        document = {
            "outcome": "EXPRESSION_ONLY",
            "for_review": {OLD: [1, 2], NEW: found, "empty_declarations": empty},
            "law_chain": {
                "laws": [{"witnesses": [{**said, "witness": f"w{n}"} for n in range(9)]}]
            },
        }
        before = copy.deepcopy(document)
        shown = Q.readable(document, Path("r.json"), Path("r.rows.jsonl"))
        self.assertEqual(document, before)
        self.assertNotIn(OLD, shown["for_review"])
        self.assertEqual(shown["for_review"][NEW], found)
        self.assertIn("r.rows.jsonl", shown["rows_of_each_group"])
        self.assertEqual(
            [(e["pointer"], e["count"]) for e in shown["for_review"]["empty_declarations"]],
            [("/fixture_cases/*/given/steps", 9), ("/unresolved", 1)],
        )
        (witnesses,) = shown["law_chain"]["laws"][0]["witnesses"]
        self.assertEqual((witnesses["count"], witnesses["first"]), (9, ["w0", "w1", "w2"]))


class TestBlindReview(unittest.TestCase):
    """Every point of a blind review is reconciled or stands as unresolved."""

    CLAIMS = {
        "c1": {"semantic_key": "scope"},
        "c2": {"semantic_key": "limit"},
        "c3": {"semantic_key": "limit"},
    }

    def points(
        self, seen: list[str], held: list[str], said: tuple[str, str] = ("material", "material")
    ) -> dict[str, str]:
        finding = {"message_id": "m1", "assessment": said[0], "semantic_keys": seen}
        entry = {"assessment": said[1], "claim_ids": held}
        found = Q.fidelity.entries(
            sys.modules["validate_expression"].blind_points([finding], {"m1": entry}, self.CLAIMS)
        )
        self.assertTrue(all(("reason" in p) == (p["state"] == "unresolved") for p in found))
        return {str(p.get("semantic_key")): p["state"] for p in found}

    def test_each_point_has_a_state(self) -> None:
        self.assertEqual(self.points(["scope"], ["c1"]), {"scope": "reconciled"})
        self.assertEqual(self.points(["limit"] * 2, ["c2", "c3"]), {"limit": "reconciled"})
        self.assertEqual(self.points(["limit"], ["c2", "c3"]), {"limit": "unresolved"})
        self.assertEqual(
            self.points(["scope", "time"], ["c1", "c2"]),
            {"scope": "reconciled", "time": "unresolved", "limit": "unresolved"},
        )
        disagree = self.points(["scope"], ["c1"], ("material", "immaterial"))
        self.assertEqual(disagree, {"scope": "reconciled", "None": "unresolved"})

    def test_a_review_that_is_only_claimed_is_unresolved(self) -> None:
        class Args:
            omission_review = None

        silent = {"warnings": [{"code": "INDEPENDENT_OMISSION_REVIEW"}]}
        self.assertEqual(Q.blind_review(silent, Args)["unresolved"], [])
        claimed = {"warnings": [{"code": "OMISSION_REVIEW_UNVERIFIED"}]}
        (point,) = Q.blind_review(claimed, Args)["unresolved"]
        self.assertEqual(point["state"], "unresolved")


class TestPlaces(unittest.TestCase):
    def test_a_key_in_digits_is_no_place_in_a_list(self) -> None:
        case = {"when": [{"request": {"5": "a word"}}]}
        place = ["when", "0", "request", "5"]
        self.assertEqual(groups.keys(case, place), ["when", "request", "5"])
        why = groups.TestData({}, set()).place(case, place, "a word")
        self.assertEqual(why, "no contract and no law names its field")


class TestChanges(unittest.TestCase):
    """Which rules are changed, and when a change is proven to make no difference."""

    def document(self, *steps: dict[str, Any]) -> dict[str, Any]:
        result = {"record": {"level": {"const": 1}, "of": {"list": [{"const": "a"}]}}}
        ends = [("ok", "success"), ("no", "refusal"), ("odd", "refusal")]
        return {
            "invalid_input": "odd",
            "steps": list(steps),
            "finish": {"outcome": "ok"},
            "effects": [],
            "outcomes": [{"id": i, "class": c, "result": copy.deepcopy(result)} for i, c in ends],
        }

    @staticmethod
    def guard(op: str, *args: Any) -> dict[str, Any]:
        return {
            "guard": {"require": {"op": op, "args": list(args)}, "otherwise": {"outcome": "no"}}
        }

    def test_each_rule_is_changed_once(self) -> None:
        a, b = {"var": "input.a"}, {"var": "input.b"}
        both = self.guard("and", {"op": "lt", "args": [a, b]}, {"op": "eq", "args": [a, b]})
        document = self.document(both)
        before = copy.deepcopy(document)
        found = {(place, what): made for place, what, made, _ in weaker.changes(document)}
        self.assertEqual(document, before)
        named = {what for _, what in found}
        for what in ("guard removed", "part removed", "lt became le", "eq became ne", "answers 2"):
            self.assertIn(what, named)
        self.assertIn(("/outcomes/0/result/record/of/list/0/const", "answers 'a changed'"), found)
        (without,) = found["/steps/0", "guard removed"]
        self.assertEqual([o["id"] for o in without["outcomes"]], ["ok", "odd"])
        (left,) = found["/steps/0/guard/require/args/0", "part removed"]
        self.assertEqual(left["steps"][0]["guard"]["require"], {"op": "eq", "args": [a, b]})

    def test_every_operator_and_every_value_has_a_change(self) -> None:
        """F2553-1: what the grammar allows in an answer or a step is changed or counted as not built."""
        a, word = {"var": "input.a"}, {"sym": "open", "sort": "state"}
        digest = {"op": "digest", "canonicalization": "rfc8785", "encoding": "bare", "of": a}
        document = self.document(
            self.guard("or", {"op": "is_null", "var": "input.a"}, {"op": "not", "args": [a]}),
            {"derive": {"name": "sum", "sort": "int", "value": {"op": "add", "args": [a, a]}}},
            {"derive": {"name": "key", "sort": "digest", "value": digest}},
            {"derive": {"name": "same", "sort": "int", "value": a}},
        )
        document["enums"] = [{"id": "state", "values": ["open", "closed"]}]
        document["outcomes"][0]["result"] = {
            "record": {
                "const": {"const": None},  # members may be called like the grammar's own words
                "op": a,
                "pick": {"op": "ite", "args": [{"op": "eq", "args": [a, word]}, a, {"const": 2}]},
                "new": {"op": "median", "args": []},
            }
        }
        found = {(place, what): list(made) for place, what, made, _ in weaker.changes(document)}
        result = "/outcomes/0/result/record"
        for change in (
            ("/steps/0/guard/require/args/0", "is_null turned around"),
            ("/steps/0/guard/require/args/1", "not removed"),
            ("/steps/1/derive/value", "add became sub"),
            ("/steps/2/derive/value/encoding", "another encoding"),
            ("/steps/2/derive/value/canonicalization", "another canonicalization"),
            ("/steps/2/derive/value/of", "another value than input.a"),
            ("/steps/3/derive/value", "another value than input.a"),
            ("/finish/outcome", "ends in another outcome than ok"),
            (f"{result}/const/const", "answers 'changed'"),
            (f"{result}/op", "another value than input.a"),
            (f"{result}/pick", "the two values changed places"),
            (f"{result}/pick/args/0", "eq became ne"),
            (f"{result}/pick/args/0/args/1", "another word than open"),
            (f"{result}/pick/args/2/const", "became 3"),
        ):
            with self.subTest(change):
                self.assertTrue(found[change])
                self.assertTrue(all(made != document for made in found[change]))
        # An operator this list does not know is named with nothing to ask, so it is not built.
        self.assertEqual(found[f"{result}/new", "median has no other form here"], [])

    def test_the_bound_counts_every_contract_that_is_written(self) -> None:
        left = {"text": 25, "runs": 9}
        taken = weaker.charged(iter([{"n": n} for n in range(9)]), 10, left)
        self.assertEqual([next(taken)["n"] for _ in range(3)], [0, 1, 2])
        with self.assertRaises(weaker.BoundReached):
            next(taken)
        self.assertEqual(left["text"], -5)

    def test_only_a_proven_change_makes_no_difference(self) -> None:
        a, b = {"var": "input.a"}, {"var": "input.b"}
        smaller = {"op": "ite", "args": [{"op": "le", "args": [a, b]}, a, b]}
        other = {"op": "ite", "args": [{"op": "le", "args": [a, b]}, a, {"const": 3}]}
        once = self.guard("le", a, b)

        def proven(*steps: dict[str, Any]) -> set[tuple[str, str]]:
            document = self.document(*steps)
            return {(place, what) for place, what, _, why in weaker.changes(document) if why}

        derive = {"derive": {"name": "least", "sort": "int", "value": smaller}}
        self.assertEqual(proven(derive), {("/steps/0/derive/value/args/0", "le became lt")})
        derive = {"derive": {"name": "least", "sort": "int", "value": other}}
        self.assertEqual(proven(derive), set())
        self.assertEqual(proven(once), set())
        self.assertEqual(proven(once, once), {("/steps/1", "guard removed")})
        self.assertEqual(proven(once, self.guard("lt", a, b)), set())

    def test_what_was_not_asked_is_never_called_noticed(self) -> None:
        class Judge:
            """A compiler whose every call answers ``said``, and that builds unless ``refuses``."""

            said, refuses = True, False
            behavior = mock.Mock(callable_parameters=lambda document: ["request"])

            def operation(self, document: dict[str, Any]) -> dict[str, Any]:
                return document

            def first_valid(self, made: Iterator[dict[str, Any]]) -> dict[str, Any]:
                if self.refuses:
                    raise ValueError("it breaks a rule")
                return next(made)

            def steps(self, case: dict[str, Any]) -> list[dict[str, Any]]:
                return [{"operation": "one"}]

            def holds(self, case: Any, operations: dict[str, Any], form: str) -> bool:
                return self.said or operations["one"] is document

        document = {**self.document(self.guard("le", 1, 2)), "ports": []}
        judge, cases = Judge(), [{"id": "c"}]

        def asked(contracts: dict[str, Any], cases: list[dict[str, Any]]) -> dict[str, Any]:
            return weaker.asked(judge, contracts, cases)

        judge.said = False
        found = asked({"one": document}, cases)
        (row,) = found["operations"]
        self.assertEqual(row["noticed"], row["changes"])
        self.assertTrue(found["every_change_was_noticed"])
        # Who reads that every change was noticed meets, as the next entry of the written report, what
        # no run changes (F2553-5).
        entries = sorted(found)
        beside = entries[entries.index("every_change_was_noticed") + 1]
        self.assertEqual((beside, found[beside]), ("never_changed", weaker.NEVER_CHANGED))
        with mock.patch.object(weaker, "MAX_TEXT", 1):
            found = asked({"one": document}, cases)
        (row,) = found["operations"]
        self.assertEqual((row["noticed"], row["not_asked"]), (1, row["changes"] - 1))
        self.assertFalse(found["every_change_was_noticed"])
        judge.refuses = True
        found = asked({"one": document}, cases)
        (row,) = found["operations"]
        self.assertEqual(len(row["not_built"]), row["changes"])
        self.assertFalse(found["every_change_was_noticed"])
        judge.refuses = False
        for contracts, given in (({}, []), ({"one": None}, cases), ({"one": document}, [])):
            self.assertFalse(asked(contracts, given)["every_change_was_noticed"])


if __name__ == "__main__":
    unittest.main()
