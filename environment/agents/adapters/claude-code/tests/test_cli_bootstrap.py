"""CLI surface caller: clone governance only when absent, then the shared installer."""

from __future__ import annotations

import os
import subprocess
import tempfile
import unittest
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[1] / "cli" / "bootstrap.sh"
REQUIRED = (
    "CANONICAL_LAW.md",
    "AGENTS.md",
    "ops/scripts/ensure_uv_environment.sh",
    "ops/scripts/claude_projection.py",
    "ops/scripts/reconcile_claude_settings.py",
)
RECORDER = '#!/usr/bin/env bash\nprintf "%s %s\\n" "{name}" "$*" >> "$HOME/calls.log"\nexit {rc}\n'


def _git(*args: str, cwd: Path) -> None:
    subprocess.run(
        ["git", "-c", "user.name=t", "-c", "user.email=t@example.invalid", *args],
        cwd=cwd,
        check=True,
        capture_output=True,
    )


class CliBootstrapTests(unittest.TestCase):
    def setUp(self) -> None:
        self._dir = tempfile.TemporaryDirectory()
        self.addCleanup(self._dir.cleanup)
        root = Path(self._dir.name)
        self.home = root / "home"
        self.home.mkdir()
        self.workspace = root / "ws"
        self.workspace.mkdir()
        self.remote = root / "remote"
        self.remote.mkdir()
        self._fixture_remote(install_rc=0)

    def _fixture_remote(self, *, install_rc: int) -> None:
        for relative in REQUIRED:
            path = self.remote / relative
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text("fixture\n", encoding="utf-8")
        install = self.remote / "environment/agents/adapters/claude-code/install.sh"
        install.parent.mkdir(parents=True, exist_ok=True)
        install.write_text(RECORDER.format(name="install", rc=install_rc), encoding="utf-8")
        (self.remote / "ops/scripts/ensure_authority_checkout.sh").write_text(
            RECORDER.format(name="authority", rc=0), encoding="utf-8"
        )
        _git("init", "-q", "-b", "main", cwd=self.remote)
        _git("add", "-A", cwd=self.remote)
        _git("commit", "-q", "-m", "fixture", cwd=self.remote)

    def _run(self, *extra: str) -> subprocess.CompletedProcess[str]:
        env = {
            "HOME": str(self.home),
            "PATH": os.environ["PATH"],
            "L9_GOVERNANCE_REMOTE": f"file://{self.remote}",
            "GIT_CONFIG_NOSYSTEM": "1",
        }
        return subprocess.run(
            ["bash", str(SCRIPT), "--workspace", str(self.workspace), *extra],
            env=env,
            capture_output=True,
            text=True,
            check=False,
        )

    def _calls(self) -> list[str]:
        log = self.home / "calls.log"
        return log.read_text(encoding="utf-8").splitlines() if log.exists() else []

    def test_absent_governance_is_cloned_then_installed_and_authority_provisioned(self) -> None:
        result = self._run()
        self.assertEqual(result.returncode, 0, result.stderr)
        gov = self.home / ".cursor-governance"
        self.assertTrue((gov / "CANONICAL_LAW.md").is_file())
        self.assertFalse((self.home / ".cursor-governance.partial").exists())
        calls = self._calls()
        self.assertEqual(
            calls[0], f"install --governance {gov} --workspace {self.workspace.resolve()}"
        )
        self.assertEqual(calls[1], "authority ")

    def test_existing_clone_is_never_fetched_or_reset(self) -> None:
        self.assertEqual(self._run().returncode, 0)
        gov = self.home / ".cursor-governance"
        head = subprocess.run(
            ["git", "-C", str(gov), "rev-parse", "HEAD"], capture_output=True, text=True
        ).stdout
        (gov / "AGENTS.md").write_text("local edit\n", encoding="utf-8")
        (self.remote / "AGENTS.md").write_text("upstream moved\n", encoding="utf-8")
        _git("commit", "-qam", "upstream", cwd=self.remote)
        result = self._run()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("not fetched or reset", result.stdout)
        self.assertEqual((gov / "AGENTS.md").read_text(encoding="utf-8"), "local edit\n")
        after = subprocess.run(
            ["git", "-C", str(gov), "rev-parse", "HEAD"], capture_output=True, text=True
        ).stdout
        self.assertEqual(head, after)

    def test_incomplete_existing_directory_is_refused_untouched(self) -> None:
        gov = self.home / ".cursor-governance"
        gov.mkdir()
        (gov / "keep.txt").write_text("mine\n", encoding="utf-8")
        result = self._run()
        self.assertEqual(result.returncode, 1)
        self.assertIn("not a complete governance checkout", result.stderr)
        self.assertEqual((gov / "keep.txt").read_text(encoding="utf-8"), "mine\n")
        self.assertEqual(self._calls(), [])

    def test_failed_install_is_blocked_after_authority_attempt(self) -> None:
        install = self.remote / "environment/agents/adapters/claude-code/install.sh"
        install.write_text(RECORDER.format(name="install", rc=3), encoding="utf-8")
        _git("commit", "-qam", "failing install", cwd=self.remote)
        result = self._run()
        self.assertEqual(result.returncode, 1)
        self.assertIn("adapter install exited 3", result.stderr)

    def test_workspace_flag_without_a_value_exits_instead_of_looping(self) -> None:
        result = subprocess.run(
            ["bash", str(SCRIPT), "--workspace"],
            env={"HOME": str(self.home), "PATH": os.environ["PATH"]},
            capture_output=True,
            text=True,
            check=False,
            timeout=5,
        )
        self.assertEqual(result.returncode, 1)
        self.assertIn("--workspace requires a directory", result.stderr)
        self.assertEqual(self._calls(), [])

    def test_cloud_session_defers_to_the_web_setup_script(self) -> None:
        env = {"HOME": str(self.home), "PATH": os.environ["PATH"], "CLAUDE_CODE_REMOTE": "true"}
        result = subprocess.run(
            ["bash", str(SCRIPT)], env=env, capture_output=True, text=True, check=False
        )
        self.assertEqual(result.returncode, 0)
        self.assertFalse((self.home / ".cursor-governance").exists())


if __name__ == "__main__":
    unittest.main()
