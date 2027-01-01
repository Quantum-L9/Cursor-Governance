"""The compiler's own list for a service, sorted without a loss and with each place right.

Needs the two checkouts ``test_native_qualification.py`` names, and is skipped without them.
"""

from __future__ import annotations

import importlib
import importlib.util
import os
import sys
import unittest
from collections import Counter
from pathlib import Path
from typing import Any

SKILL = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(SKILL / "scripts"))

from birth_questions import NOT_DEFINED, open_questions  # noqa: E402

COMPILER = os.environ.get("L9_SEMANTIC_COMPILER_SRC", "")
SOURCE = Path(COMPILER, "src")
LISTS = SOURCE / "l9_semantic_compiler/product/service_readiness.py"
TARGET = "l9.binding/python-http-service@1"
MODE = {"model": "direct_service_invocation", "public_entry_modes": ["http"]}


@unittest.skipUnless(
    COMPILER and LISTS.is_file(), "set L9_SEMANTIC_COMPILER_SRC to a compiler that lists them"
)
class TestListOfTheCompiler(unittest.TestCase):
    def setUp(self) -> None:
        if str(SOURCE) not in sys.path:
            sys.path.insert(0, str(SOURCE))
        self.closure = importlib.import_module("l9_semantic_compiler.product.birth_closure")
        self.lists = importlib.import_module("l9_semantic_compiler.product.service_readiness")

    def sorted(self, **sections: Any) -> tuple[dict[str, Any], dict[str, Any]]:
        """(the compiler's list for a service with these sections, what the skill makes of it)."""
        topology = {"product": {"kind": "service"}, **sections}
        judged = self.lists.judge_service(self.closure.service_evidence(topology, TARGET))
        refusals = self.lists.service_refusals(judged)
        birth = {"requirements": {}, "refusals": refusals, "service": judged}
        return judged, open_questions(birth)

    def test_no_entry_is_lost_and_none_stands_twice(self) -> None:
        judged, found = self.sorted()
        listed = [*judged["requirements"], *judged["birth_requirements_of_this_compiler"]]
        still_open = Counter(e["requirement"] for e in listed if e["verdict"] != "fulfilled")
        named = Counter(
            name
            for part in (found["questions"], found["follows_from_them"])
            for row in part
            for name in row["needed_for"]
        )
        named.update(row["requirement"] for row in found["no_field_settles_them"])
        self.assertEqual(named, still_open)
        counts = found["service_requirements"]["counts"]
        self.assertEqual(sum(counts.values()), len(listed))
        self.assertEqual(found["service_requirements"]["not_applicable"], judged["not_applicable"])
        self.assertEqual(len(found["no_strict_birth_for_this_kind"]), 1, NOT_DEFINED)

    def test_what_follows_is_made_by_a_build_and_every_question_names_a_declaration(self) -> None:
        _, found = self.sorted()
        asked = {q["field"]: q["artifact"] for q in found["questions"]}
        self.assertEqual(asked["deployment.model"], "product-topology.yaml")
        self.assertEqual(set(asked.values()), {"product-topology.yaml"})
        self.assertIn("capabilities.provides", asked)
        sections = {f["field"].partition(".")[0] for f in found["follows_from_them"]}
        self.assertFalse(sections & {field.partition(".")[0] for field in asked})

    def test_what_is_declared_is_not_asked_again(self) -> None:
        _, before = self.sorted()
        _, after = self.sorted(consumption=MODE, deployment={"model": "independent_runtime"})
        gone = {q["field"] for q in before["questions"]} - {q["field"] for q in after["questions"]}
        settled = {"consumption.model", "consumption.public_entry_modes", "deployment.model"}
        self.assertEqual(gone, settled)


if __name__ == "__main__":
    unittest.main()
