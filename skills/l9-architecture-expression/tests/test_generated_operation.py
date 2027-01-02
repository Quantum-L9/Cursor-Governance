"""The compiler's rendered operation is loaded as a module, the way a product loads it.

No compiler is needed: a stand-in renders the source and the module under test loads it.
"""

from __future__ import annotations

import ast
import sys
import unittest
from pathlib import Path
from typing import Any
from unittest import mock

SCRIPTS = Path(__file__).resolve().parent.parent / "scripts"
sys.path.insert(0, str(SCRIPTS))

import weakened_rules as weaker  # noqa: E402

SOURCE = '''"""Generated: n\u00e4chste."""
from __future__ import annotations

LEVEL = {level}


class Answer:
    def __init__(self, value: dict[str, int]) -> None:
        self.value = value


def operation(*, request: object) -> Answer:
    return Answer({{"level": LEVEL}})
'''


def compiler(render: Any) -> weaker.Compiler:
    """The module's own compiler, whose passes are one stand-in."""
    passes = mock.Mock()
    passes.lower_python_behavior.side_effect = lambda document, **_: document
    passes.render_python_behavior.side_effect = render
    with mock.patch.object(weaker.importlib, "import_module", return_value=passes):
        return weaker.Compiler({})


def rendered(document: dict[str, Any]) -> bytes:
    return SOURCE.format(level=document["level"]).encode("utf-8")


class TestGeneratedOperation(unittest.TestCase):
    def test_each_operation_keeps_the_rule_it_was_generated_from(self) -> None:
        # Both are asked side by side: the changed one must not replace the unchanged one.
        made = compiler(rendered)
        before, after = made.operation({"level": 1}), made.operation({"level": 2})
        self.assertEqual(before(request={}).value, {"level": 1})
        self.assertEqual(after(request={}).value, {"level": 2})

    def test_a_generated_module_is_not_registered(self) -> None:
        known = set(sys.modules)
        operation = compiler(rendered).operation({"level": 1})
        self.assertEqual(operation.__module__, "generated")
        self.assertNotIn("generated", set(sys.modules) - known)

    def test_source_that_fails_says_so(self) -> None:
        # The caller lists the reason under ``not_built``, so the error must reach it unchanged.
        with self.assertRaisesRegex(ZeroDivisionError, "division by zero"):
            compiler(lambda _: b"1 / 0\n").operation({})

    def test_no_script_runs_text_with_exec_or_eval(self) -> None:
        # L9-PYTHON-EXEC-EVAL-USE blocks a release on any such call.
        found = [
            f"{path.name}:{node.lineno}"
            for path in sorted(SCRIPTS.rglob("*.py"))
            for node in ast.walk(ast.parse(path.read_bytes()))
            if isinstance(node, ast.Call)
            and isinstance(node.func, ast.Name)
            and node.func.id in ("exec", "eval")
        ]
        self.assertEqual(found, [])


if __name__ == "__main__":
    unittest.main()
