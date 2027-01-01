"""Laws followed to witnesses that a real compiler binds and l9-conformance really runs.

Needs what ``test_native_composition.py`` needs. The receipt test also needs L9_CONFORMANCE_ROOT, a
Quantum-L9/l9-conformance checkout, and is skipped without it.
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

TESTS = Path(__file__).resolve().parent


def load(name: str, path: Path) -> Any:
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


P = load("l9_native_composition_tests", TESTS / "test_native_composition.py")
C, N = P.C, P.N
CONFORMANCE = os.environ.get("L9_CONFORMANCE_ROOT", "")
RUNNER = """
import json, sys
from pathlib import Path
from l9_conformance.runner import ClosureRunRequest, run_closure
work = Path(sys.argv[1])
print(json.dumps(run_closure(ClosureRunRequest(
    closure_path=work / "closure/closure.json", product_root=work / "product",
    timeout_seconds=60.0, reproduction="test"))))
"""
WITNESSES = """\
from helpers import tallied

WITNESSES = {}


def witness(name):
    def keep(function):
        WITNESSES[name] = function
        return function

    return keep


@witness("tally.adds")
def adds():
    assert tallied(2, 3).value["total"] == 5


@witness("tally.declines")
def declines():
    BODY
"""
HELPERS = """\
import disposable_top


def tallied(left, right):
    return disposable_top.tally(request={"left": left, "right": right})
"""
REAL = 'assert tallied(-1, 3).outcome == "below"'


class LawCase(P.CompositionCase):
    @classmethod
    def setUpClass(cls) -> None:
        C.NativeClosureCase.setUpClass.__func__(cls)
        shared = tempfile.TemporaryDirectory()
        cls.addClassCleanup(shared.cleanup)
        cls.shared = Path(shared.name)

    def witnessed(self, name: str, body: str = REAL, **registered: str) -> Any:
        """A product whose two laws are proven by functions of its own suite."""

        def suite(repository: dict[str, Any]) -> None:
            structure = repository["repository_structure"]
            structure["conformance_harness_roots"] = ["proof"]
            structure["conformance_witnesses"] = "witnesses:WITNESSES"

        made = self.pack_of(self.base / name, "top", repository=suite)
        cases = made.files[N.CASES]
        cases["fixture_cases"] = []
        del cases["local_call_surfaces"]
        names = {"adds": "tally.adds", "declines": "tally.declines", **registered}
        laws = [entry["law_ref"] for entry in cases["law_index"]]
        cases["witnesses"] = [
            {"id": ident, "cites": [law]} for ident, law in zip(names.values(), laws, strict=True)
        ]
        made.write()
        proof = made.pack / self.make.SOURCE / "proof"
        proof.mkdir()
        (proof / "witnesses.py").write_text(WITNESSES.replace("BODY", body))
        (proof / "helpers.py").write_text(HELPERS)
        return made

    def ran(self, made: Any, name: str) -> Path:
        root, out = self.base / f"{name}-run", self.base / f"{name}-out"
        shutil.copytree(made.pack / self.make.SOURCE, root)
        done = self.command("birth-closure", root, out)
        self.assertTrue(done["accepted"], done["said"])
        tool = load("l9_runner_workdir", Path(N.COMPILER, "tools/runner_workdir.py"))
        work = tool.assemble(out, root, self.base / f"{name}-work")
        env = {**os.environ, "PYTHONPATH": CONFORMANCE}
        command = [sys.executable, "-B", "-c", RUNNER, str(work)]
        told = subprocess.run(command, capture_output=True, text=True, env=env)
        self.assertEqual(told.returncode, 0, told.stderr[-3000:])
        path = self.base / f"{name}-receipt.json"
        path.write_text(told.stdout.splitlines()[-1])
        return path

    def chain(self, report: dict[str, Any]) -> dict[str, str]:
        return {law["law"]: law["state"] for law in report["law_chain"]["laws"]}


for inherited in [name for name in dir(P.CompositionCase) if name.startswith("test_")]:
    setattr(LawCase, inherited, None)


class TestWitnessedLaw(LawCase):
    def test_witness_that_runs_a_real_operation_counts_and_is_not_called_run(self) -> None:
        report = self.qualify(self.witnessed("real"))
        self.assert_sound(report, "QUALIFIED_FOR_COMPILATION")
        self.assertEqual(set(self.chain(report).values()), {"not_run"})
        for law in report["law_chain"]["laws"]:
            (witness,) = law["witnesses"]
            self.assertEqual(witness["operations"], ["tally"])

    def test_witness_in_name_only(self) -> None:
        """It is always reported, and it blocks only when it holds no code at all.

        A decorator that only registers does nothing else, and the closed list allows no other.
        """
        states = ["in_name_only", "not_run"]
        report = self.qualify(self.witnessed("computes", body="assert len('ab') == 2"))
        self.assert_sound(report, "QUALIFIED_FOR_COMPILATION")
        (item,) = report["for_review"]["witnesses_without_the_product"]
        self.assertEqual(item["witness"], "tally.declines")
        self.assertIn("has a witness in name only", item["detail"])
        self.assertEqual(sorted(self.chain(report).values()), states)

        decorated = self.witnessed("decorated", body="pass")
        written = self.witnessed("written", body="pass")
        path = written.pack / self.make.SOURCE / "proof" / "witnesses.py"
        text = path.read_text().replace('@witness("tally.declines")\n', "")
        path.write_text(text + '\n\nWITNESSES["tally.declines"] = declines\n')
        for made in (decorated, written):
            with self.subTest(made.base.name):
                report = self.qualify(made)
                (finding,) = report["findings"]
                self.assertEqual(finding["code"], "WITNESS_RUNS_NO_OPERATION")
                self.assertEqual(sorted(self.chain(report).values()), states)

    def test_witness_nothing_registers(self) -> None:
        report = self.qualify(self.witnessed("ghost", declines="tally.ghost"))
        self.assertIn("witness_not_registered", [f["code"] for f in report["findings"]])

    @unittest.skipUnless(CONFORMANCE, "set L9_CONFORMANCE_ROOT to run")
    def test_only_a_receipt_of_this_pack_says_that_a_witness_ran(self) -> None:
        made = self.witnessed("real")
        wrong = self.witnessed("wrong", body=REAL.replace("below", "ok"))
        receipt, failed = self.ran(made, "real"), self.ran(wrong, "wrong")
        flags = ("--conformance-root", CONFORMANCE, "--conformance-receipt")
        report = self.qualify(made, *flags, str(receipt))
        self.assertTrue(
            report["law_chain"]["receipt"]["about_this_pack"],
            [report["law_chain"]["receipt"], [f["detail"][:300] for f in report["findings"]]],
        )
        self.assertEqual(set(self.chain(report).values()), {"passed"})
        self.assertEqual(
            sorted(self.chain(self.qualify(wrong, *flags, str(failed))).values()),
            ["failed", "passed"],
        )
        edited = json.loads(receipt.read_text())
        edited["claim"] = "more than was shown"
        (self.base / "edited.json").write_text(json.dumps(edited))
        for why, path in {"another pack": failed, "edited": self.base / "edited.json"}.items():
            with self.subTest(why):
                report = self.qualify(made, *flags, str(path))
                self.assertEqual([f["code"] for f in report["findings"]], ["RECEIPT_NOT_USABLE"])
                self.assertEqual(set(self.chain(report).values()), {"not_run"})

    @unittest.skipUnless(CONFORMANCE, "set L9_CONFORMANCE_ROOT to run")
    def test_the_example_with_behavior_really_does_what_its_witnesses_say(self) -> None:
        made = self.make.dependency_with_behavior(self.base, self.revision, Path(N.AUTHORITY))
        receipt = self.ran(made.write(), "lending")
        flags = ("--conformance-root", CONFORMANCE, "--conformance-receipt", str(receipt))
        report = self.qualify(made, *flags)
        self.assert_sound(report, "QUALIFIED_FOR_COMPILATION")
        self.assertEqual(set(self.chain(report).values()), {"passed"})
        self.assertEqual(len(self.chain(report)), 3)


if __name__ == "__main__":
    unittest.main()
