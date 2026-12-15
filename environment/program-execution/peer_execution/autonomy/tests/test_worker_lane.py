from __future__ import annotations

import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

# unittest discovery (validate_autonomy.py) loads no pytest conftest: bind peer_execution here.
_PROGRAM_EXECUTION = str(Path(__file__).resolve().parents[3])
if _PROGRAM_EXECUTION not in sys.path:
    sys.path.append(_PROGRAM_EXECUTION)

from peer_execution.autonomy.worker_lane import GitWorktreeLane  # noqa: E402


@unittest.skipUnless(shutil.which("git"), "git is required")
class WorkerLaneTests(unittest.TestCase):
    def test_create_run_and_remove_worktree(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            repo = root / "repo"
            lanes = root / "lanes"
            repo.mkdir()
            subprocess.run(["git", "init"], cwd=repo, check=True, capture_output=True)
            subprocess.run(
                ["git", "config", "user.email", "test@example.com"],
                cwd=repo,
                check=True,
            )
            subprocess.run(
                ["git", "config", "user.name", "Test"],
                cwd=repo,
                check=True,
            )
            (repo / "README.md").write_text("base\n", encoding="utf-8")
            subprocess.run(["git", "add", "README.md"], cwd=repo, check=True)
            subprocess.run(
                ["git", "commit", "-m", "base"], cwd=repo, check=True, capture_output=True
            )

            lane = GitWorktreeLane(
                repo=repo,
                lane_root=lanes,
                campaign_id="campaign",
                action_id="action",
            )
            path = lane.create()
            self.assertTrue(path.is_dir())
            self.assertTrue((path / ".cursor-commands").is_symlink())
            self.assertTrue((path / ".cursor/plans").is_symlink())
            self.assertTrue((path / ".cursor/governance/CANONICAL_LAW.md").is_symlink())
            result = lane.run(["git", "status", "--short"])
            self.assertEqual(result.returncode, 0)
            lane.remove(force=True)
            self.assertFalse(path.exists())


if __name__ == "__main__":
    unittest.main()
