"""Audit of SKILL-E5 at 84c9892c9 (F2553-5): what the check does not try must be named.

``never_changed`` tells a reader what ``every_change_was_noticed`` says nothing about. Three more parts
of a contract are never changed: which variable an operator reads, the order of the guards, and the class
of an outcome. Each may be tried or named; silence about one is the defect. No compiler is needed.
"""

from __future__ import annotations

import sys
import unittest
from pathlib import Path
from typing import Any

SKILL = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(SKILL / "scripts"))

import weakened_rules as weaker  # noqa: E402

COUNT, LIMIT = {"var": "input.count"}, {"var": "input.limit"}


def guard(left: dict[str, Any], right: dict[str, Any], otherwise: str) -> dict[str, Any]:
    require = {"op": "le", "args": [left, right]}
    return {"guard": {"require": require, "otherwise": {"outcome": otherwise}}}


def contract() -> dict[str, Any]:
    plain = {"record": {"n": {"const": 1}}}
    ends = [("ok", "success"), ("many", "refusal"), ("high", "refusal"), ("odd", "refusal")]
    return {
        "invalid_input": "odd",
        "steps": [guard(COUNT, LIMIT, "many"), guard(LIMIT, {"const": 9}, "high")],
        "finish": {"outcome": "ok"},
        "effects": [],
        "outcomes": [{"id": i, "class": c, "result": plain} for i, c in ends],
    }


class TestWhatIsNotTriedIsNamed(unittest.TestCase):
    def setUp(self) -> None:
        self.named = str(weaker.NEVER_CHANGED).lower()
        self.made = [
            made for *_, several, _ in weaker.changes(contract()) for made in several
        ]  # every contract that is asked

    def test_another_variable_in_a_condition_is_tried_or_named(self) -> None:
        """``used <= limit`` for ``count <= limit`` passes when every call gives both the same."""
        tried = any(
            len(made["steps"]) == 2
            and made["steps"][0]["guard"]["require"].get("op") == "le"
            and made["steps"][0]["guard"]["require"]["args"][0] != COUNT
            for made in self.made
        )
        self.assertTrue(tried or "variable" in self.named, weaker.NEVER_CHANGED)

    def test_another_order_of_the_guards_is_tried_or_named(self) -> None:
        """The first guard that fails decides, so the order is a rule (``program.guard``)."""
        turned = list(reversed(contract()["steps"]))
        tried = any(made["steps"] == turned for made in self.made)
        self.assertTrue(tried or "order" in self.named, weaker.NEVER_CHANGED)

    def test_another_class_of_an_outcome_is_tried_or_named(self) -> None:
        """A caller reads ``outcome_class``, and ``unavailable`` for ``refusal`` is a valid contract."""
        classes = {o["id"]: o["class"] for o in contract()["outcomes"]}
        tried = any(o["class"] != classes[o["id"]] for made in self.made for o in made["outcomes"])
        self.assertTrue(tried or "class" in self.named, weaker.NEVER_CHANGED)

    def test_the_members_of_a_digested_value_are_tried_or_named(self) -> None:
        """F2562-2: a member added to what a digest is taken of is another contract too."""
        digested = {"op": "digest", "canonicalization": "rfc8785", "encoding": "bare"}
        value = {**digested, "of": {"record": {"count": COUNT}}}
        made = contract()
        made["steps"] = [{"derive": {"name": "key", "sort": "digest", "value": value}}]
        tried = any(
            set(other["steps"][0]["derive"]["value"]["of"]["record"]) != {"count"}
            for *_, several, _ in weaker.changes(made)
            for other in several
        )
        members = [entry for entry in weaker.NEVER_CHANGED if "member" in entry]
        self.assertTrue(tried or any("digest" in entry for entry in members), members)


if __name__ == "__main__":
    unittest.main()
