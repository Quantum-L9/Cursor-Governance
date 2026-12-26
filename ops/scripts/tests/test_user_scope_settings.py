#!/usr/bin/env python3
"""User-scope settings survive a project directory that is not a repository.

Covers audit findings B-01, B-18, B-21 and acceptance tests T-19 … T-22, T-26.

The audited session's project directory was /home/user — the multi-repo parent,
not a repository. Claude Code read the committed per-repo .claude/settings.json
only as an additional-directory source: its ten hook registrations never
executed and its env block never applied. User scope is read regardless of
project directory, which makes it the floor that this class of session cannot
fall through.
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import pytest

# Runs the real settings reconciler with ``--root`` pointed at this checkout,
# so it is a live-tree writer and shares the other live-tree tests' xdist
# group; the full rationale lives in
# ops/scripts/tests/test_governance_refresh_receipt.py.
pytestmark = pytest.mark.xdist_group("live_repo_tree")

REPO = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPO / "ops" / "scripts"))
RECONCILER = REPO / "ops" / "scripts" / "reconcile_claude_settings.py"
#: The authoritative resolver — one owner for "where is governance".
L9_ENV_LIB = REPO / "ops" / "scripts" / "resolve_governance_paths.sh"

MANAGED = (
    "hooks",
    "permissions",
    "skillOverrides",
    "env",
    "workflowSizeGuideline",
    "syncClaudeAiSkills",
)


class UserScopeSettingsTests(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.home = Path(self._tmp.name)
        (self.home / ".claude").mkdir(parents=True)
        self.addCleanup(self._tmp.cleanup)

    def _reconcile(self, *args: str) -> subprocess.CompletedProcess[str]:
        env = dict(os.environ)
        env["HOME"] = str(self.home)
        return subprocess.run(
            ["python3", str(RECONCILER), "--root", str(REPO), "--skip-gov", *args],
            capture_output=True,
            text=True,
            env=env,
            check=False,
        )

    @property
    def _settings(self) -> Path:
        return self.home / ".claude" / "settings.json"

    @property
    def _manifest(self) -> Path:
        return self.home / ".claude" / "settings.l9-manifest.json"

    # -- T-19: the hooks land in user scope ---------------------------------

    def test_every_hook_registration_lands_in_user_scope(self) -> None:
        result = self._reconcile()
        self.assertEqual(result.returncode, 0, result.stderr)
        settings = json.loads(self._settings.read_text(encoding="utf-8"))
        commands = [
            entry["command"]
            for group in settings["hooks"].values()
            for matcher in group
            for entry in matcher["hooks"]
        ]
        # 22 registrations covering 20 distinct hook scripts: skill_usage_logger
        # is registered twice (PreToolUse and UserPromptExpansion), and so is
        # operator_merge_instruction_wrap.py (UserPromptSubmit and, matched to
        # l9-pr-remediation, UserPromptExpansion). Four are fail-closed gates
        # (merge, local execution, memory, and the coding-agent binding gate on
        # the file tools); eighteen are observers. The two Stop observers,
        # memory_writeback.py and governance_handoff_writeback.py, run in
        # parallel once per publication. ci_parity_posttool.py is an observer;
        # ci_parity_push_gate.py was unregistered and deleted with CI-parity's
        # PR-path role (2026-12-03, docs/decisions/ADR-0057-ci-parity-retired-from-pr-path.md).
        # session_debt_wrap.py remains invocable but is not a Stop/bootstrap
        # registration.
        # bootstrap_capability_preflight is the first SessionStart observer so
        # capability ownership and the hosted REST-only transport rule are
        # present before agents choose tools. session_deps_cloud.sh keeps its
        # own concurrent SessionStart registration and timeout rather than
        # consuming the governance-hydration hook budget.
        # operator_merge_instruction_wrap.py is the UserPromptSubmit observer that
        # records the operator's explicit merge instructions (CANONICAL_LAW
        # §6.2.13); at UserPromptExpansion it records a typed /l9-pr-remediation
        # as the fleet instruction (§6.2.15). It decides nothing and never blocks.
        # session_end_close.py (SessionEnd) and session_authored_paths_wrap.py
        # (PostToolUse on the file tools) are observers: Claude Code parity with
        # Cursor's sessionEnd close + authored-path preserve (2026-11-14).
        # swarm_role_gate_wrap.py (PreToolUse on mcp__claude-code-remote__.*) is a gate
        # for /lcto swarm children, and context7_stack_pretool.py is registered as the
        # gate it always behaved as (it denies) — 2026-11-15.
        # hook_timeout_posttool.py (PostToolUse, every tool) is an observer that
        # names a PreToolUse hook the host timed out — 2026-12-03 (HOOK-TIMING-LEDGER).
        # session_assignment_posttool.py (PostToolUse on get_session|get_event) is an
        # observer that records an auditor's host-observed CTO assignment — 2026-12-08 (A3).
        # coding_agent_scope_backstop_wrap.py (Stop) is the GATE-FX D5 backstop for the CTO
        # no-code rule, an observer that never blocks a stop on its own fault — 2026-12-08
        # (GATE-FX-2).
        # plan_memory_prefetch_wrap.py (UserPromptSubmit) is an observer: the shared
        # planning-prompt memory prefetch, default ON on Claude as on Cursor —
        # 2026-12-11 (MEM-ON, CANONICAL_LAW MEMORY_ON_V1 item 1).
        # session_state_start.py (SessionStart) and session_state_hook.py (Stop, SessionEnd,
        # PostToolUse on Bash) are observers that keep the session record in l9-state behind
        # L9_SESSION_STATE, default off, and never block — 2026-12-21
        # (CAMPAIGN-STATE-CONVERGENCE WP4, FO-4/FO-5).
        # cto_wakeup_state.py (UserPromptSubmit, PostToolUse on ReadNotifications) is an
        # observer: a CTO wake-up turn gets State's current view as context; it never
        # blocks or rewrites — 2026-12-21 (FO-30).
        # session_state_hook.py is also registered on UserPromptSubmit — 2026-12-25
        # (L9-UNIVERSAL-AGENT-MEMORY-01 PR-1): a cold SessionStart that could not reach State
        # is retried at the first prompt, which also carries the operator's objective.
        # capability_utilization_pretool.py (PreToolUse on AskUserQuestion|Write) and
        # capability_utilization_stop.py (Stop) are observers: the first denies a credential
        # request or a first new source file made with no capability check in the session,
        # and lets the call through when it cannot run; the second records capability use
        # each turn — 2026-12-26 (L9-SCU-OPERATIONAL-CONSUMPTION-01).
        self.assertEqual(len(commands), 36, "every L9 hook registration must reach user scope")
        self.assertEqual(sum("--class gate" in c for c in commands), 6)
        self.assertEqual(sum("--class observer" in c for c in commands), 30)
        names = {c.rsplit(" ", 1)[-1].rstrip("'") for c in commands}
        self.assertEqual(len(names), 30, "thirty distinct hook scripts")
        self.assertIn("capability_utilization_pretool.py", names)
        self.assertIn("capability_utilization_stop.py", names)
        self.assertIn("cto_wakeup_state.py", names)
        self.assertIn("session_state_start.py", names)
        self.assertIn("session_state_hook.py", names)
        self.assertIn("plan_memory_prefetch_wrap.py", names)
        self.assertIn("coding_agent_scope_backstop_wrap.py", names)
        self.assertIn("hook_timeout_posttool.py", names)
        self.assertIn("swarm_role_gate_wrap.py", names)
        self.assertIn("session_end_close.py", names)
        self.assertIn("session_authored_paths_wrap.py", names)
        session_start_commands = [
            entry["command"]
            for matcher in settings["hooks"]["SessionStart"]
            for entry in matcher["hooks"]
        ]
        self.assertIn("bootstrap_capability_preflight.sh", session_start_commands[0])
        stop_commands = [
            entry["command"] for matcher in settings["hooks"]["Stop"] for entry in matcher["hooks"]
        ]
        self.assertEqual(
            [c.rsplit(" ", 1)[-1].rstrip("'") for c in stop_commands],
            [
                "memory_writeback.py",
                "governance_handoff_writeback.py",
                "coding_agent_scope_backstop_wrap.py",
                "session_state_hook.py",
                "capability_utilization_stop.py",
            ],
            "both post-publish handoff hooks, the CTO scope backstop, the session-state "
            "observer and the capability-utilization observer reach user scope",
        )

    def test_managed_keys_are_all_present(self) -> None:
        self._reconcile()
        settings = json.loads(self._settings.read_text(encoding="utf-8"))
        for key in MANAGED:
            self.assertIn(key, settings, f"{key} must reach user scope")

    def test_hook_commands_resolve_governance_at_invocation_time(self) -> None:
        """Not at install time — the clone is ephemeral and re-created per env."""
        self._reconcile()
        settings = json.loads(self._settings.read_text(encoding="utf-8"))
        for group in settings["hooks"].values():
            for matcher in group:
                for entry in matcher["hooks"]:
                    self.assertIn("$HOME/.cursor-governance", entry["command"])
                    self.assertNotIn(str(self.home), entry["command"])

    # -- T-20 / T-22: the manifest bounds what L9 owns ----------------------

    def test_preexisting_user_keys_survive_and_manifest_lists_only_ours(self) -> None:
        self._settings.write_text(
            json.dumps({"theme": "dark", "enabledPlugins": ["x"], "myOwnKey": 42}),
            encoding="utf-8",
        )
        self._reconcile()
        settings = json.loads(self._settings.read_text(encoding="utf-8"))
        self.assertEqual(settings["theme"], "dark")
        self.assertEqual(settings["enabledPlugins"], ["x"])
        self.assertEqual(settings["myOwnKey"], 42)

        manifest = json.loads(self._manifest.read_text(encoding="utf-8"))
        self.assertEqual(manifest["schema"], "l9.claude-user-settings-manifest.v1")
        for key in MANAGED:
            self.assertIn(key, manifest["managed_keys"])
        for key in ("theme", "enabledPlugins", "myOwnKey"):
            self.assertNotIn(key, manifest["managed_keys"])

    def test_uninstall_removes_exactly_the_manifest_set(self) -> None:
        self._settings.write_text(json.dumps({"theme": "dark", "myOwnKey": 42}), encoding="utf-8")
        self._reconcile()
        result = self._reconcile("--uninstall-user")
        self.assertEqual(result.returncode, 0, result.stderr)

        settings = json.loads(self._settings.read_text(encoding="utf-8"))
        self.assertEqual(settings["theme"], "dark")
        self.assertEqual(settings["myOwnKey"], 42)
        for key in MANAGED:
            self.assertNotIn(key, settings, f"{key} must be removed on uninstall")
        self.assertFalse(self._manifest.exists())

    def test_uninstall_without_a_manifest_refuses_to_guess(self) -> None:
        self._settings.write_text(json.dumps({"hooks": {"mine": []}}), encoding="utf-8")
        result = self._reconcile("--uninstall-user")
        self.assertEqual(result.returncode, 0)
        settings = json.loads(self._settings.read_text(encoding="utf-8"))
        self.assertIn("hooks", settings, "an unclaimed key must not be stripped")

    # -- T-21: idempotence --------------------------------------------------

    def test_second_run_produces_no_change(self) -> None:
        self._reconcile()
        first = self._settings.read_bytes()
        first_manifest = self._manifest.read_bytes()
        self._reconcile()
        self.assertEqual(self._settings.read_bytes(), first)
        self.assertEqual(self._manifest.read_bytes(), first_manifest)

    def test_check_mode_reports_drift_without_writing(self) -> None:
        result = self._reconcile("--check")
        self.assertNotEqual(result.returncode, 0, "missing settings is drift")
        self.assertFalse(self._settings.exists(), "--check must not write")

    # -- issue #690: claude.ai account skill sync stays disabled -------------

    def test_account_skill_sync_disabled_and_retained_across_reconciliation(self) -> None:
        """`false` is honoured from user scope; a user `true` is drift, not policy."""
        self._settings.write_text(
            json.dumps({"theme": "dark", "syncClaudeAiSkills": True}), encoding="utf-8"
        )
        self.assertNotEqual(self._reconcile("--check").returncode, 0, "a true is drift")
        self._reconcile()
        settings = json.loads(self._settings.read_text(encoding="utf-8"))
        self.assertIs(settings["syncClaudeAiSkills"], False)
        self.assertEqual(settings["theme"], "dark")
        first = self._settings.read_bytes()
        self._reconcile()
        self.assertEqual(self._settings.read_bytes(), first, "second run must not churn")
        self.assertEqual(self._reconcile("--check").returncode, 0)


class NonLoginShellEnvTests(unittest.TestCase):
    """T-26: the durable env must resolve in a shell that reads no profile."""

    def _resolve(self, home: Path, env_file: Path | None) -> str:
        script = f'source "{L9_ENV_LIB}"; l9_governance_dir'
        env = {"HOME": str(home), "PATH": os.environ.get("PATH", "")}
        if env_file is not None:
            env["L9_SESSION_ENV_FILE"] = str(env_file)
        # `bash -c` with no -l and no -i: no ~/.profile, no ~/.bashrc.
        return subprocess.run(
            ["bash", "-c", script], capture_output=True, text=True, env=env, check=True
        ).stdout.strip()

    def test_non_login_shell_reads_the_durable_env_file(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            home = Path(tmp)
            env_file = home / "cloud-session.env"
            env_file.write_text("export L9_GOVERNANCE_DIR=/custom/gov\n", encoding="utf-8")
            self.assertEqual(self._resolve(home, env_file), "/custom/gov")

    def test_falls_back_to_the_contract_default(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            home = Path(tmp)
            self.assertEqual(self._resolve(home, home / "absent.env"), f"{home}/.cursor-governance")

    def test_unexpanded_home_literal_is_refused(self) -> None:
        """The .env-format field performs no expansion; that value names nothing."""
        with tempfile.TemporaryDirectory() as tmp:
            home = Path(tmp)
            env_file = home / "cloud-session.env"
            env_file.write_text(
                "export L9_GOVERNANCE_DIR='$HOME/.cursor-governance'\n", encoding="utf-8"
            )
            self.assertEqual(self._resolve(home, env_file), f"{home}/.cursor-governance")


if __name__ == "__main__":
    unittest.main()
