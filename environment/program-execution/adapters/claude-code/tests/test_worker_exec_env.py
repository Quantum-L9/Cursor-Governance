"""Lane PEC-7: the PE worker sees the interpreter the controller validates with.

Live defect (run 20261206T160344Z-5035d9): the DeepSeek worker's own validation raised
``ModuleNotFoundError: pydantic`` while the controller's identical command passed, and
``worker_validation_claim`` failed the batch. ``provider.invoke`` built the worker environment
from the inherited environment plus route and lock variables and never applied
``pec.exec_env``, which the controller does (``run_campaign`` and ``controller.py``) and whose
contract is one resolution for both sides.

The ``claude`` launch is stubbed at ``run_argv`` (no live worker). Everything that builds the
environment is the real code, and the interpreter comparison runs real subprocesses.
"""

from __future__ import annotations

import importlib.util
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

PE_ROOT = Path(__file__).resolve().parents[3]
# APPEND, never insert(0): see test_turn_budget.py and peer_execution.imports.pe_script.
if str(PE_ROOT) not in sys.path:
    sys.path.append(str(PE_ROOT))

from peer_execution.provider import CanonicalExecutionRequest  # noqa: E402
from peer_execution.subprocess_runner import _merge_environment  # noqa: E402

PROVIDER = Path(__file__).resolve().parents[1] / "provider.py"
EXEC_ENV = PE_ROOT / "core/program-execution-controller-template/scripts/pec/exec_env.py"
PROBE = 'python3 -c "import sys; print(sys.executable)"'
EXEC_KEYS = ("PATH", "VIRTUAL_ENV", "PYTHONPATH")
AUTHORITY = {
    "schema": "l9.program-execution.autonomy-authority.v1",
    "owns_program_state": False,
    "task_id": "TASK-001",
    "adapter_session_id": "adapter-session-fixture",
    "lease_id": "lease-fixture",
    "agent_id": "agent-fixture",
    "runtime_database": "/tmp/autonomy-runtime.sqlite3",
    "repository_root": "/tmp",
    "workspace": "/tmp/workspace",
    "attempt_number": 1,
    "authority_digest": "sha256:" + "0" * 64,
}


def _load(path: Path, name: str, source: bytes | None = None):
    """Load *path* (or *source* compiled as if it were *path*) as module *name*."""
    if source is None:
        spec = importlib.util.spec_from_file_location(name, path)
        if spec is None or spec.loader is None:  # pragma: no cover - defensive
            raise RuntimeError(f"cannot load {path}")
        module = importlib.util.module_from_spec(spec)
        sys.modules[name] = module
        spec.loader.exec_module(module)
        return module
    module = importlib.util.module_from_spec(importlib.util.spec_from_loader(name, loader=None))
    module.__file__ = str(path)
    sys.modules[name] = module
    exec(compile(source, str(path), "exec"), module.__dict__)  # noqa: S102 - test-only base load
    return module


def _request(worktree: Path) -> CanonicalExecutionRequest:
    return CanonicalExecutionRequest(
        execution_id="EXEC-001",
        task_id="TASK-001",
        program_lock_digest="d" * 64,
        rendered_contract_digest="c" * 64,
        worktree_ref=str(worktree),
        objective="Prove the worker resolves the controller's interpreter.",
        context_manifest_ref="context.json",
        context_manifest_digest="a" * 64,
        rendered_contract={"validation_commands": ["git status --short"]},
        worker_instruction="do the thing",
        permission_profile_ref="repo-local-bounded",
        permission_profile={
            "profile_ref": "repo-local-bounded",
            "allowed_actions": ["inspect", "local_write"],
            "denied_actions": ["push"],
        },
        inference_budget={},
        timeout_budget={"dispatch_seconds": 1800, "poll_seconds": 30},
        requested_capabilities=("local_write",),
        telemetry_context={},
        provider_ref="claude-code",
        execution_profile_ref="worker-default",
        autonomy_authority=dict(AUTHORITY),
    )


class _Result:
    returncode = 0
    exit_code = 0
    stdout = '{"result": "ok"}'
    stderr = ""
    timed_out = False
    duration_seconds = 0.0


def worker_environment(module, worktree: Path) -> dict[str, str]:
    """The ``environment`` provider.invoke hands run_argv for the claude launch."""
    captured: dict[str, dict[str, str]] = {}

    def fake_run_argv(argv, **kwargs):
        if argv and argv[0] == "claude":
            captured["environment"] = dict(kwargs["environment"])
        return _Result()

    with patch.object(module, "run_argv", fake_run_argv):
        try:
            module.ClaudeCodeProvider(worktree, worktree).invoke(_request(worktree))
        except Exception:
            # Post-dispatch parsing is not under test; the environment was captured first.
            if "environment" not in captured:
                raise
    return captured["environment"]


def run_as_worker(environment: dict[str, str], worktree: Path) -> str:
    """Run the probe the way the worker would: its environment over the inherited one."""
    completed = subprocess.run(
        ["bash", "-c", PROBE],
        cwd=worktree,
        env=_merge_environment(os.environ, environment),
        capture_output=True,
        text=True,
        check=True,
    )
    return completed.stdout.strip()


class WorkerExecEnvTests(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name)
        self.worktree = self.root / "worktree"
        self.worktree.mkdir()
        self.provider = _load(PROVIDER, "claude_provider_exec_env_test")
        # The very instance provider.invoke resolves with (load_module is idempotent).
        self.exec_env = self.provider.load_module(EXEC_ENV, "pes_claude_pec_exec_env")
        # Keep any user-level route out of these launches.
        patcher = patch.dict(os.environ, {"L9_PE_INFERENCE_ROUTE": ""})
        patcher.start()
        self.addCleanup(patcher.stop)
        self.addCleanup(self._tmp.cleanup)

    def _venv(self) -> Path:
        venv = self.root / "toolchain-venv"
        subprocess.run(
            [sys.executable, "-m", "venv", "--without-pip", str(venv)],
            check=True,
            capture_output=True,
        )
        return venv

    def _controller(self) -> str:
        resolved = self.exec_env.resolve_exec_env(self.worktree)
        result = self.exec_env.run_validation_command(PROBE, self.worktree, exec_env=resolved)
        self.assertEqual(result["status"], "PASS", result)
        return result["stdout"].strip()

    # --- red before, green after: one interpreter on both sides --------------------------

    def test_worker_and_controller_resolve_the_same_venv_interpreter(self) -> None:
        venv = self._venv()
        python = venv / "bin" / "python3"
        with patch.dict(os.environ, {"L9_PE_PYTHON": str(python)}):
            environment = worker_environment(self.provider, self.worktree)
            worker = run_as_worker(environment, self.worktree)
            controller = self._controller()
        self.assertEqual(controller, str(python))
        self.assertEqual(worker, controller)

    # --- where each variable comes from --------------------------------------------------

    def test_path_and_virtual_env_come_from_resolve_exec_env(self) -> None:
        venv = self._venv()
        env = {"L9_PE_PYTHON": str(venv / "bin" / "python3")}
        with patch.dict(os.environ, env):
            os.environ.pop("PYTHONPATH", None)
            resolved = self.exec_env.resolve_exec_env(self.worktree).env
            environment = worker_environment(self.provider, self.worktree)
        self.assertEqual(environment["PATH"], resolved["PATH"])
        self.assertEqual(environment["VIRTUAL_ENV"], resolved["VIRTUAL_ENV"])
        self.assertEqual(environment["VIRTUAL_ENV"], str(venv))
        # The resolution does not set PYTHONPATH here, so the worker gets none.
        self.assertNotIn("PYTHONPATH", environment)

    def test_pythonpath_is_never_one_the_resolution_did_not_set(self) -> None:
        venv = self._venv()
        env = {"L9_PE_PYTHON": str(venv / "bin" / "python3"), "PYTHONPATH": "/inherited/site"}
        with patch.dict(os.environ, env):
            resolved = self.exec_env.resolve_exec_env(self.worktree).env
            environment = worker_environment(self.provider, self.worktree)
            merged = _merge_environment(os.environ, environment)
        # The resolution strips an inherited PYTHONPATH (pec.exec_env, #1399), so the key
        # may be absent there. Python reads an empty PYTHONPATH as unset, so the worker's
        # effective value must equal the resolution's, and the inherited one never survives.
        self.assertEqual(merged.get("PYTHONPATH") or None, resolved.get("PYTHONPATH") or None)
        self.assertNotIn("/inherited/site", merged.get("PYTHONPATH", ""))

    def test_route_lock_and_authority_variables_are_unchanged(self) -> None:
        venv = self._venv()
        with patch.dict(os.environ, {"L9_PE_PYTHON": str(venv / "bin" / "python3")}):
            with_exec = worker_environment(self.provider, self.worktree)
        with patch.object(self.provider, "worker_exec_environment", lambda _w: {}):
            without = worker_environment(self.provider, self.worktree)
        self.assertEqual(
            {k: v for k, v in with_exec.items() if k not in EXEC_KEYS},
            {k: v for k, v in without.items() if k not in EXEC_KEYS},
        )
        self.assertEqual(with_exec["L9_PE_WORKER"], "1")
        self.assertEqual(with_exec["L9_AUTONOMY_REQUIRED"], "1")
        self.assertEqual(with_exec["L9_PROGRAM_LOCK_DIGEST"], "sha256:" + "d" * 64)

    def test_a_resolution_that_cannot_be_made_leaves_the_inherited_environment(self) -> None:
        def refuse(_cwd=None):
            raise self.exec_env.ExecEnvError("no donor toolchain")

        with (
            patch.dict(os.environ, {"L9_PE_PYTHON": sys.executable}),
            patch.object(self.exec_env, "resolve_exec_env", refuse),
        ):
            environment = worker_environment(self.provider, self.worktree)
        self.assertFalse(set(EXEC_KEYS) & set(environment))

    # --- the non-PEC path is byte-identical ------------------------------------------------

    def _inherited_already_resolved(self) -> dict[str, str]:
        """An inherited environment the resolution changes nothing in."""
        resolved = self.exec_env.resolve_exec_env(self.worktree).env
        env = {"PATH": resolved["PATH"]}
        if "VIRTUAL_ENV" in resolved:
            env["VIRTUAL_ENV"] = resolved["VIRTUAL_ENV"]
        return env

    def test_nothing_resolved_differently_adds_no_variable(self) -> None:
        with patch.dict(os.environ, self._inherited_already_resolved()):
            if "VIRTUAL_ENV" not in self.exec_env.resolve_exec_env(self.worktree).env:
                os.environ.pop("VIRTUAL_ENV", None)
            environment = worker_environment(self.provider, self.worktree)
        self.assertFalse(set(EXEC_KEYS) & set(environment))

    def test_nothing_resolved_differently_matches_the_base_revision(self) -> None:
        """With nothing resolving differently, the exec_env merge adds nothing at all.

        The baseline is this same provider with the merge switched off, not the
        provider at origin/main: that one also differs by every deliberate change a
        PR makes to the worker environment, which is not what this test is about.
        """
        with patch.dict(os.environ, self._inherited_already_resolved()):
            if "VIRTUAL_ENV" not in self.exec_env.resolve_exec_env(self.worktree).env:
                os.environ.pop("VIRTUAL_ENV", None)
            now = worker_environment(self.provider, self.worktree)
            with patch.object(self.provider, "worker_exec_environment", lambda _w: {}):
                then = worker_environment(self.provider, self.worktree)
        self.assertEqual(now, then)


if __name__ == "__main__":  # pragma: no cover
    unittest.main()
