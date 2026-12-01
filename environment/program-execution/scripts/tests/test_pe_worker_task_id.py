"""G33 finding 1: a contract task id must not reach the worker argv or brief path unchecked."""

from __future__ import annotations

import importlib.util
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

PE_ROOT = Path(__file__).resolve().parents[2]
SCRIPT = PE_ROOT / "scripts/pe_worker.py"


def _load():
    spec = importlib.util.spec_from_file_location("pe_worker_task_id_under_test", SCRIPT)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"cannot load {SCRIPT}")
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


class TaskIdBoundaryTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.mod = _load()

    def test_option_shaped_task_id_is_refused_before_argv(self) -> None:
        # {task_id} is substituted after the template is split, so it stays one
        # argument; a value starting with "-" still reaches the worker as an option.
        with self.assertRaises(self.mod.WorkerError):
            self.mod.worker_argv(
                "echo {task_id}",
                task_id="--output=/etc/passwd",
                worktree=Path("/nonexistent/wt"),
                brief=Path("/nonexistent/brief.md"),
            )

    def test_task_id_cannot_place_the_brief_outside_runtime_worker(self) -> None:
        with tempfile.TemporaryDirectory() as raw:
            root = Path(raw)
            worktree = root / "wt"
            workspace = root / "ws"
            worktree.mkdir()
            subprocess.run(["git", "init", "-q"], cwd=worktree, check=True)
            subprocess.run(
                [
                    "git",
                    "-c",
                    "user.email=t@example.com",
                    "-c",
                    "user.name=t",
                    "commit",
                    "-q",
                    "--allow-empty",
                    "-m",
                    "init",
                ],
                cwd=worktree,
                check=True,
            )
            base = subprocess.run(
                ["git", "rev-parse", "HEAD"],
                cwd=worktree,
                check=True,
                capture_output=True,
                text=True,
            ).stdout.strip()
            with self.assertRaises(self.mod.WorkerError):
                self.mod.invoke_worker(
                    {"id": "../../../escaped", "execution_kind": "repo_local"},
                    {"base_sha": base, "writable_paths": ["x.txt"]},
                    worktree,
                    workspace=workspace,
                    command="true",
                )
            self.assertFalse((root / "escaped.BRIEF.md").exists(), "brief escaped runtime/worker")

    def test_ordinary_task_id_still_expands(self) -> None:
        argv = self.mod.worker_argv(
            "echo {task_id}",
            task_id="TASK-001",
            worktree=Path("/nonexistent/wt"),
            brief=Path("/nonexistent/brief.md"),
        )
        self.assertEqual(argv[1:], ["TASK-001"])


if __name__ == "__main__":
    unittest.main()
