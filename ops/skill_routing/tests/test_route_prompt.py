#!/usr/bin/env python3
"""Unit tests for the Cursor-primary shared skill-routing scorer."""

from __future__ import annotations

import importlib.util
import json
import sys
import unittest
from pathlib import Path
from typing import Any

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
ROUTER_PATH = ROOT / "ops" / "skill_routing" / "route_prompt.py"
REGISTRY_PATH = ROOT / "ops" / "generated" / "skill-registry.json"
USER_TEXT_PATH = ROOT / "ops" / "skill_routing" / "user_text.py"
CASES_PATH = HERE / "skill_routing_cases.json"


def load_router():
    spec = importlib.util.spec_from_file_location("l9_skill_routing_test", ROUTER_PATH)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


class SkillRouterCases(unittest.TestCase):
    router: Any
    registry: dict[str, Any]
    cases: list[dict[str, Any]]

    @classmethod
    def setUpClass(cls) -> None:
        cls.router = load_router()
        cls.registry = json.loads(REGISTRY_PATH.read_text(encoding="utf-8"))
        cls.cases = json.loads(CASES_PATH.read_text(encoding="utf-8"))["cases"]

    def test_cases(self) -> None:
        for case in self.cases:
            with self.subTest(prompt=case["prompt"]):
                result = self.router.route_prompt(case["prompt"], self.registry)
                actual_primary = result["primary"] if result else None
                self.assertEqual(case.get("expected_primary"), actual_primary)
                if result:
                    self.assertEqual(case.get("expected_supporting", []), result["supporting"])
                    if "expected_source" in case:
                        self.assertEqual(case["expected_source"], result.get("source"))
                    for forbidden in case.get("forbidden", []):
                        self.assertNotEqual(forbidden, result["primary"])
                        self.assertNotIn(forbidden, result["supporting"])

    def test_registry_rel_is_ops_owned(self) -> None:
        self.assertEqual(
            self.router.REGISTRY_REL.as_posix(),
            "ops/generated/skill-registry.json",
        )


def load_user_text():
    spec = importlib.util.spec_from_file_location("l9_skill_routing_user_text_test", USER_TEXT_PATH)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


class PhraseBoundaries(unittest.TestCase):
    """G24: a phrase matches whole tokens; a slash phrase is never inside a path."""

    router: Any

    @classmethod
    def setUpClass(cls) -> None:
        cls.router = load_router()

    def hit(self, prompt: str, phrase: str) -> bool:
        return bool(self.router.phrase_hit(self.router.normalize(prompt), phrase))

    def test_slash_phrase_inside_a_path_is_not_a_hit(self) -> None:
        self.assertFalse(self.hit("See ops/autonomy/pr_board.py line 40", "/autonomy"))
        self.assertFalse(self.hit("See ops/autonomy/pr_board.py line 40", "/pr"))
        self.assertFalse(self.hit("run the diff/ffmpeg helper", "/ff"))
        self.assertFalse(self.hit("open skills/l9-repo-sync/scripts/ff.sh", "/ff"))

    def test_slash_phrase_as_its_own_token_is_a_hit(self) -> None:
        self.assertTrue(self.hit("/ff", "/ff"))
        self.assertTrue(self.hit("/ff --clone", "/ff"))
        self.assertTrue(self.hit("please run /autonomy now", "/autonomy"))
        self.assertTrue(self.hit("/pr 812", "/pr"))

    def test_word_phrase_needs_token_boundaries(self) -> None:
        self.assertFalse(self.hit("see the code-review comments", "review comments"))
        self.assertFalse(self.hit("make ffmpeg", "make ff"))
        self.assertTrue(self.hit("please review pr 72", "review pr"))
        self.assertTrue(self.hit("Review PR 72.", "review pr"))
        self.assertTrue(self.hit("fast-forward the ssot", "fast-forward"))

    def test_typo_tolerance_is_kept(self) -> None:
        self.assertTrue(self.hit("improe the skills", "improve the skills"))


class UserAuthoredText(unittest.TestCase):
    """G24: only text the user typed is scored."""

    user_text: Any
    router: Any
    registry: dict[str, Any]

    @classmethod
    def setUpClass(cls) -> None:
        cls.user_text = load_user_text()
        cls.router = load_router()
        cls.registry = json.loads(REGISTRY_PATH.read_text(encoding="utf-8"))

    def test_plain_prompt_is_unchanged(self) -> None:
        self.assertEqual(self.user_text.user_authored_text("/ff --clone"), "/ff --clone")

    def test_task_notification_is_not_user_text(self) -> None:
        text = (
            "<task-notification>agent finished: PR #812 ready to merge, no merge blockers, "
            "ops/autonomy/pr_board.py</task-notification>"
        )
        self.assertEqual(self.user_text.user_authored_text(text).strip(), "")

    def test_relayed_handback_is_not_user_text(self) -> None:
        text = (
            '<system-reminder id="7291332e4e71a3d1">\nAnother Claude session sent a message:\n'
            '<agent-message from="af2a6dd73a0fd9aee">\n[Subagent hand-back] /autonomy campaign '
            "done; review pr 812 is ready to merge.\n</agent-message>\n"
            '</system-reminder id="7291332e4e71a3d1">'
        )
        self.assertEqual(self.user_text.user_authored_text(text).strip(), "")

    def test_unclosed_relay_envelope_drops_the_whole_prompt(self) -> None:
        text = '<wake reason="external-event"><event source="github">/pr 812 review pr'
        self.assertEqual(self.user_text.user_authored_text(text).strip(), "")

    def test_bare_handback_marker_drops_the_whole_prompt(self) -> None:
        text = "[Subagent hand-back] /autonomy bounded autonomy campaign finished"
        self.assertEqual(self.user_text.user_authored_text(text).strip(), "")

    def test_user_text_around_an_envelope_is_kept(self) -> None:
        text = "<task-notification>CI green on #96</task-notification>\n/ff --clone"
        self.assertEqual(self.user_text.user_authored_text(text).strip(), "/ff --clone")

    def test_fenced_code_and_pastes_are_not_user_text(self) -> None:
        text = (
            "why does this fail?\n```\n/autonomy bounded autonomy campaign\n```\n"
            '<pasted_content id="x">review pr 72, merge blockers</pasted_content>\n'
            "> /ff the ssot\n"
        )
        cleaned = self.user_text.user_authored_text(text)
        self.assertIn("why does this fail?", cleaned)
        for leaked in ("/autonomy", "review pr", "/ff"):
            self.assertNotIn(leaked, cleaned)

    def test_typed_slash_command_record_keeps_the_invocation(self) -> None:
        text = (
            "<command-message>ff</command-message>\n<command-name>/ff</command-name>\n"
            "<command-args>--clone</command-args>"
        )
        self.assertEqual(self.user_text.user_authored_text(text).strip(), "/ff --clone")

    def test_local_command_output_is_not_user_text(self) -> None:
        text = "<local-command-stdout>/autonomy bounded autonomy campaign</local-command-stdout>"
        self.assertEqual(self.user_text.user_authored_text(text).strip(), "")

    def test_route_user_prompt_returns_none_when_nothing_remains(self) -> None:
        text = (
            "<task-notification>review pr 812: merge blockers, ready to merge</task-notification>"
        )
        self.assertIsNone(self.router.route_user_prompt(text, self.registry))
        routed = self.router.route_user_prompt("/ff", self.registry)
        self.assertIsNotNone(routed)
        self.assertEqual(routed["primary"], "l9-repo-sync")


if __name__ == "__main__":
    unittest.main()
