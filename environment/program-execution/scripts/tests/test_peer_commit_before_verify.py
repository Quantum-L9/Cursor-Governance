"""PE-HARDEN: the Peer Core runner commits before the Controller verifies.

Three live runs (pec-campaign_source-20261208T210548Z-f7d013,
-20261208T211023Z-04bc82, -20261208T211213Z-0a5932) verified the provider's
uncommitted tree, so the verdict named the base as its candidate, and only then
committed. These cases pin the runner half of the repair at its owner,
``_finish_peer_unit``:

* the provider's effects are committed before ``pec verify`` runs, so the
  verdict sees a candidate other than the base;
* the runner never completes a HEAD other than the one the verdict named.
"""

from __future__ import annotations

import importlib.util
import os
import subprocess
import sys
import tempfile
import unittest
import unittest.mock
from pathlib import Path
from typing import Any

PE_ROOT = Path(__file__).resolve().parents[2]
SCRIPT = PE_ROOT / "scripts/run_campaign.py"
OUTPUT = "out/result.md"
DELIVERABLE = (
    "# Result\n\nThe task produced a real deliverable with enough prose to be "
    "unmistakably not the rendered stub.\n"
)


def _load(name: str, path: Path) -> Any:
    spec = importlib.util.spec_from_file_location(name, path)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"cannot load {path}")
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


def _git(repo: Path, *args: str) -> str:
    completed = subprocess.run(
        ["git", "-C", str(repo), *args],
        check=True,
        capture_output=True,
        text=True,
        env={
            **os.environ,
            "GIT_AUTHOR_NAME": "t",
            "GIT_AUTHOR_EMAIL": "t@example.invalid",
            "GIT_COMMITTER_NAME": "t",
            "GIT_COMMITTER_EMAIL": "t@example.invalid",
        },
    )
    return completed.stdout.strip()


class PeerCommitBeforeVerifyTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.mod = _load("run_campaign_pe_harden", SCRIPT)

    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.tmp = Path(self._tmp.name)
        self.workspace = self.tmp / "runtime"
        self.workspace.mkdir()
        self.worktree = self.tmp / "wt"
        self.worktree.mkdir()
        _git(self.worktree, "init", "-q")
        _git(self.worktree, "config", "user.email", "t@example.invalid")
        _git(self.worktree, "config", "user.name", "t")
        (self.worktree / "README.md").write_text("base\n", encoding="utf-8")
        _git(self.worktree, "add", "README.md")
        _git(self.worktree, "commit", "-q", "-m", "base")
        self.base = _git(self.worktree, "rev-parse", "HEAD")
        # The provider's effect: written, never committed (the worker cannot commit).
        (self.worktree / "out").mkdir()
        (self.worktree / OUTPUT).write_text(DELIVERABLE, encoding="utf-8")
        receipt = self.tmp / "TASK-001.attempt.json"
        receipt.write_text("{}", encoding="utf-8")
        self.unit = {
            "task": {"id": "TASK-001"},
            "task_id": "TASK-001",
            "worktree": self.worktree,
            "contract": {
                "attempt_receipt_path": str(receipt),
                "requested_actions": ["inspect", "local_write", "commit"],
                "base_sha": self.base,
            },
            "writable": [OUTPUT],
            "rel": OUTPUT,
            "title": "Result",
            "already_submitted": False,
            "grant": None,
            "pre_dispatch_baseline": {},
        }
        self.outcome = {
            "receipt": {"changed_files": [OUTPUT], "validation_results": []},
            "provider_ref": "provider",
            "execution_profile_ref": "profile",
            "status": "completed",
        }

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def _finish(self, verify: Any) -> None:
        timer = unittest.mock.MagicMock()
        with (
            unittest.mock.patch.object(self.mod, "pec_cmd", return_value={"attempt": 1}),
            unittest.mock.patch.object(self.mod, "_bind_dispatch_correlation"),
            unittest.mock.patch.object(self.mod, "relocate_host_session_residue", return_value=[]),
            unittest.mock.patch.object(
                self.mod, "_require_mediated_effects", return_value=[OUTPUT]
            ),
            unittest.mock.patch.object(self.mod, "_terminalize_root_authority", return_value=None),
            unittest.mock.patch.object(self.mod, "traced_verify", side_effect=verify),
            unittest.mock.patch.object(
                self.mod, "dispatch_kernel_change", return_value={"action": "refuse"}
            ),
        ):
            self.mod._finish_peer_unit(
                self.workspace, "camp", self.unit, self.outcome, trace=None, timer=timer
            )

    def test_the_verdict_sees_the_committed_candidate_not_the_base(self) -> None:
        seen: dict[str, str] = {}

        def verify(*_args: Any, **_kwargs: Any) -> dict[str, Any]:
            seen["head"] = _git(self.worktree, "rev-parse", "HEAD")
            seen["status"] = _git(self.worktree, "status", "--porcelain")
            return {"verdict": "FAILED", "kernel_verdict": "FAIL", "gates": {}}

        with self.assertRaises(self.mod.CampaignError):
            self._finish(verify)
        self.assertNotEqual(seen["head"], self.base)
        self.assertEqual(seen["status"], "")
        committed = _git(self.worktree, "show", "--name-only", "--format=", seen["head"])
        self.assertEqual(committed.splitlines(), [OUTPUT])

    def test_a_head_other_than_the_verified_candidate_is_never_completed(self) -> None:
        def verify(*_args: Any, **_kwargs: Any) -> dict[str, Any]:
            return {
                "verdict": "PASSED_LOCAL",
                "kernel_verdict": "PASS",
                "candidate_sha": self.base,
                "evidence_id": "EVID-1",
                "gates": {},
            }

        with self.assertRaises(self.mod.CampaignError) as raised:
            self._finish(verify)
        self.assertIn("not the verified candidate", str(raised.exception))


if __name__ == "__main__":
    unittest.main()
