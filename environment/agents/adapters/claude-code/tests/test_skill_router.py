#!/usr/bin/env python3
"""Claude UserPromptSubmit adapter tests.

Canonical scorer tests live under ops/skill_routing/tests/.
"""

from __future__ import annotations

import contextlib
import importlib.util
import io
import json
import os
import runpy
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock


def _repo_root(start: Path) -> Path:
    for parent in [start, *start.parents]:
        if (parent / "CANONICAL_LAW.md").is_file() or (parent / ".git").exists():
            return parent
    raise RuntimeError(f"repo root not found from {start}")


CANONICAL = (
    _repo_root(Path(__file__).resolve().parent)
    / "ops"
    / "skill_routing"
    / "tests"
    / "test_route_prompt.py"
)

ROOT = _repo_root(Path(__file__).resolve().parent)
HOOK = ROOT / "environment/agents/adapters/claude-code/hooks/user_prompt_skill_router.py"

TASK_NOTIFICATION = (
    "<task-notification>agent finished: PR #812 ready to merge, no merge blockers; "
    "l9-pr-remediation verdict from ops/autonomy/pr_board.py</task-notification>"
)
HANDBACK = (
    '<system-reminder id="7291332e4e71a3d1">\nAnother Claude session sent a message while you '
    'were working:\n<agent-message from="af2a6dd73a0fd9aee">\n[Subagent hand-back] The text '
    "below is the final report of a subagent. /autonomy bounded autonomy campaign finished; "
    "review pr 812 is ready to merge, merge blockers none.\n"
    '</agent-message>\n</system-reminder id="7291332e4e71a3d1">'
)


def _run(prompt: str) -> subprocess.CompletedProcess[str]:
    env = os.environ.copy()
    with tempfile.TemporaryDirectory() as home:
        env["HOME"] = home
        env["L9_GOVERNANCE_DIR"] = str(ROOT)
        env["L9_PROACTIVE_SKILLS"] = "true"
        env["L9_SKILL_USAGE_LOGGING"] = "false"
        return subprocess.run(
            [sys.executable, str(HOOK)],
            input=json.dumps({"session_id": "s", "cwd": str(ROOT), "prompt": prompt}),
            text=True,
            capture_output=True,
            env=env,
            check=False,
        )


class ClaudeSkillRouterHook(unittest.TestCase):
    def test_task_notification_gets_no_additional_context(self) -> None:
        proc = _run(TASK_NOTIFICATION)
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertNotIn("additionalContext", proc.stdout)
        self.assertNotIn("degraded", proc.stderr)

    def test_handback_gets_no_additional_context(self) -> None:
        proc = _run(HANDBACK)
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertNotIn("additionalContext", proc.stdout)
        self.assertNotIn("degraded", proc.stderr)

    def test_a_skill_already_invoked_this_session_is_not_recommended_again(self) -> None:
        prompt = "run a gap analysis of this module against prod-ready"
        with tempfile.TemporaryDirectory() as home:
            env = {**os.environ, "HOME": home, "L9_GOVERNANCE_DIR": str(ROOT)}
            env["L9_PROACTIVE_SKILLS"] = "true"

            def run(session: str) -> str:
                return subprocess.run(
                    [sys.executable, str(HOOK)],
                    input=json.dumps({"session_id": session, "cwd": str(ROOT), "prompt": prompt}),
                    text=True,
                    capture_output=True,
                    env=env,
                    check=False,
                ).stdout

            self.assertIn("`l9-gap-analysis`", run("s1"))
            self.assertIn("`l9-gap-analysis`", run("s1"), "a recommendation is not an invocation")
            log = Path(home) / ".claude" / "l9" / "skill-usage.jsonl"
            row = {
                "event": "skill_invocation",
                "session_id": "s1",
                "skill_name": "Cursor-Governance:l9-gap-analysis",
            }
            with log.open("a", encoding="utf-8") as handle:
                handle.write("{broken\n" + json.dumps(row) + "\n")
            self.assertEqual(run("s1"), "")
            self.assertIn("`l9-gap-analysis`", run("s2"), "another session is unaffected")

    def test_every_prompt_leaves_one_counts_only_outcome_row(self) -> None:
        prompts = {
            "run a gap analysis of this module against prod-ready": "routed",
            "what time is it in Lisbon": "no_route",
        }
        with tempfile.TemporaryDirectory() as home:
            env = {**os.environ, "HOME": home, "L9_GOVERNANCE_DIR": str(ROOT)}
            for switch in ("true", "false"):
                env["L9_PROACTIVE_SKILLS"] = switch
                for prompt in prompts:
                    subprocess.run(
                        [sys.executable, str(HOOK)],
                        input=json.dumps({"session_id": "s9", "cwd": str(ROOT), "prompt": prompt}),
                        text=True,
                        capture_output=True,
                        env=env,
                        check=False,
                    )
            log = (Path(home) / ".claude" / "l9" / "skill-usage.jsonl").read_text("utf-8")
            rows = [json.loads(line) for line in log.splitlines()]
            outcomes = [r["status"] for r in rows if r["event"] == "router_outcome"]
            self.assertEqual(outcomes, ["routed", "no_route", "disabled", "disabled"])
            for row in rows:
                if row["event"] == "router_outcome":
                    self.assertEqual(sorted(row), ["event", "session_id", "status", "ts"])
                    self.assertRegex(row["ts"], r"^\d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ$")
            for prompt in prompts:
                self.assertNotIn(prompt, log)

    def test_one_row_a_prompt_when_a_step_after_routing_raises(self) -> None:
        spec = importlib.util.spec_from_file_location("l9_router_hook_under_test", HOOK)
        assert spec and spec.loader
        hook = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(hook)
        rows: list[str] = []

        def broken(*_args: object) -> bool:
            raise RuntimeError("after routing")

        payload = {"session_id": "s8", "cwd": str(ROOT), "prompt": "run a gap analysis of this"}
        with (
            mock.patch.object(hook, "already_invoked", broken),
            mock.patch.object(hook, "log_outcome", lambda _p, status: rows.append(status)),
            mock.patch.object(hook.sys, "stdin", io.StringIO(json.dumps(payload))),
            mock.patch.dict(
                os.environ, {"L9_GOVERNANCE_DIR": str(ROOT), "L9_PROACTIVE_SKILLS": "true"}
            ),
            contextlib.redirect_stderr(io.StringIO()),
        ):
            self.assertEqual(hook.main(), 0)
        self.assertEqual(rows, ["degraded"])

    def test_typed_slash_command_still_hints(self) -> None:
        proc = _run("/ff")
        self.assertEqual(proc.returncode, 0, proc.stderr)
        context = json.loads(proc.stdout)["hookSpecificOutput"]["additionalContext"]
        self.assertIn("`l9-repo-sync`", context)


if __name__ == "__main__":
    unittest.main()
    runpy.run_path(str(CANONICAL), run_name="__main__")
