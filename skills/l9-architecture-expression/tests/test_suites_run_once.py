"""A suite that borrows another suite's helpers does not run that suite's tests again."""

from __future__ import annotations

import importlib.util
import sys
import unittest
from pathlib import Path

TESTS = Path(__file__).resolve().parent


def classes_that_run(path: Path) -> set[tuple[str, str]]:
    """(defining module, class) of every test unittest finds in the file, as pytest does too."""
    name = f"l9_run_once_{path.stem}"
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    found: set[tuple[str, str]] = set()
    waiting: list[unittest.TestSuite | unittest.TestCase] = [
        unittest.defaultTestLoader.loadTestsFromModule(module)
    ]
    while waiting:
        item = waiting.pop()
        if isinstance(item, unittest.TestSuite):
            waiting.extend(item)
        else:
            found.add((type(item).__module__, type(item).__name__))
    return found


class TestSuitesRunOnce(unittest.TestCase):
    def test_every_file_runs_only_the_classes_it_defines(self) -> None:
        for path in sorted(TESTS.glob("test_*.py")):
            if path == Path(__file__).resolve():
                continue
            with self.subTest(path.name):
                ran = classes_that_run(path)
                self.assertTrue(ran)
                borrowed = {found for found in ran if found[0] != f"l9_run_once_{path.stem}"}
                self.assertEqual(borrowed, set())


if __name__ == "__main__":
    unittest.main()
