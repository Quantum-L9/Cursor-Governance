"""Tool names resolve through ``TOOL_CAPABILITY_MAP`` and nowhere else (AUTH-TOOLS)."""

from __future__ import annotations

import unittest

from autonomy.adapters import tool_hook
from autonomy.errors import PolicyViolation

#: Names that the map does not hold.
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


if __name__ == "__main__":
    unittest.main()
