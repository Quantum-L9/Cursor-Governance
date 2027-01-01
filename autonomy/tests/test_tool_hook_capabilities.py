"""Tool names resolve through ``TOOL_CAPABILITY_MAP`` and nowhere else (AUTH-TOOLS)."""

from __future__ import annotations

import re
import unittest
from pathlib import Path

from autonomy.adapters import tool_hook
from autonomy.errors import PolicyViolation

ROOT = Path(__file__).resolve().parents[2]

#: Real tool names of Claude Code, Cursor and MCP servers that the map does not hold.
UNMAPPED = (
    "MultiEdit",
    "NotebookEdit",
    "Task",
    "search_replace",
    "EditNotebook",
    "ApplyPatch",
    "codebase_search",
    "mcp__github__merge_pull_request",
    "mcp__github__push_files",
    "mcp__github__get_file_contents",
    "mcp__filesystem__create_directory",
    "read",
    "",
)


class InferCapabilityTests(unittest.TestCase):
    def test_a_name_outside_the_map_is_refused_by_name(self) -> None:
        for name in UNMAPPED:
            with self.subTest(tool=name):
                self.assertNotIn(name, tool_hook.TOOL_CAPABILITY_MAP)
                with self.assertRaises(PolicyViolation) as caught:
                    tool_hook.infer_capability(name, {"path": "docs/a.md"})
                self.assertIn(repr(name), str(caught.exception))
                self.assertIn("TOOL_CAPABILITY_MAP", str(caught.exception))

    def test_a_name_in_the_map_has_the_capability_the_map_gives_it(self) -> None:
        for name, capability in tool_hook.TOOL_CAPABILITY_MAP.items():
            with self.subTest(tool=name):
                self.assertEqual(tool_hook.infer_capability(name), capability)

    def test_a_trusted_explicit_capability_is_returned_for_any_name(self) -> None:
        for name in ("Read", "mcp__filesystem__create_directory"):
            with self.subTest(tool=name):
                self.assertEqual(
                    tool_hook.infer_capability(name, {"capability": " artifact.write "}),
                    "artifact.write",
                )

    def test_an_unmapped_tool_never_reaches_the_gateway(self) -> None:
        # A bare object has no authorize_tool: reaching it would be an AttributeError.
        with self.assertRaises(PolicyViolation) as caught:
            tool_hook.pre_tool_use(
                tool_name="NotebookEdit",
                arguments={"path": "docs/a.ipynb"},
                session_id="session",
                lease_id="lease",
                agent_id="agent",
                orchestrator=object(),  # type: ignore[arg-type]
            )
        self.assertIn("TOOL_UNMAPPED", str(caught.exception))


class ReachTests(unittest.TestCase):
    """No session hook of a host goes through this inference.

    The hooks of both hosts are registered in files under these folders and run code
    under them, so a hook that reached it would name it there.
    """

    FOLDERS = ("autonomy", "hooks", "ops", "skills", "environment/agents", ".claude")
    SUFFIXES = frozenset({".py", ".sh", ".json", ".template", ".yaml"})
    #: The module itself, and the adapter that names its module path in a task document.
    ALLOWED = frozenset(
        {"autonomy/adapters/tool_hook.py", "autonomy/adapters/claude_code/adapter.py"}
    )

    def test_only_the_module_and_the_task_adapter_name_it(self) -> None:
        needle = re.compile(r"\btool_hook\b|\binfer_capability\b")
        found = set()
        for folder in self.FOLDERS:
            for path in (ROOT / folder).rglob("*"):
                rel = path.relative_to(ROOT)
                if path.suffix not in self.SUFFIXES or "tests" in rel.parts or not path.is_file():
                    continue
                if needle.search(path.read_text(encoding="utf-8", errors="replace")):
                    found.add(rel.as_posix())
        self.assertIn("autonomy/adapters/tool_hook.py", found)
        self.assertEqual(found - self.ALLOWED, set())


if __name__ == "__main__":
    unittest.main()
