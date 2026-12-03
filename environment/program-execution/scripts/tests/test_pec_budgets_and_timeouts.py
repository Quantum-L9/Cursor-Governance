"""L2-P1C: PEC timeouts and budgets are reported and resolved honestly.

Evidence: a worker killed by `worker-default` `dispatch_seconds: 1800` in final
validation was reported as MALFORMED_HOST_OUTPUT / `provider_status_fail`, and
the per-command validation budget was two constants (`run_campaign.py` 300,
`pec/exec_env.py` 300) that nothing held together.

Each regression is proven in both directions: the false report is gone, and the
real protection (a genuinely malformed output, a genuine host failure, an
ordinary FAIL) still reports as it did.
"""

from __future__ import annotations

import ast
import importlib.util
import sys
import tempfile
import unittest
from pathlib import Path
from typing import Any
from unittest.mock import patch

PE_ROOT = Path(__file__).resolve().parents[2]
# APPEND, never insert(0): see peer_execution.imports.pe_script.
if str(PE_ROOT) not in sys.path:
    sys.path.append(str(PE_ROOT))

from peer_execution.front_door import classify_outcome  # noqa: E402
from peer_execution.provider import CanonicalExecutionRequest  # noqa: E402
from peer_execution.runner import (  # noqa: E402
    DISPATCH_TIMEOUT,
    dispatch_timeout_evidence,
    run_to_terminal,
)

PROVIDER = PE_ROOT / "adapters/claude-code/provider.py"
RUN_CAMPAIGN = PE_ROOT / "scripts/run_campaign.py"
EXEC_ENV = PE_ROOT / "core/program-execution-controller-template/scripts/pec/exec_env.py"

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


def _load(path: Path, name: str) -> Any:
    spec = importlib.util.spec_from_file_location(name, path)
    if spec is None or spec.loader is None:  # pragma: no cover - defensive
        raise RuntimeError(f"cannot load {path}")
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


def _request(dispatch_seconds: int = 1800) -> CanonicalExecutionRequest:
    return CanonicalExecutionRequest(
        execution_id="EXEC-001",
        task_id="TASK-001",
        program_lock_digest="d" * 64,
        rendered_contract_digest="c" * 64,
        worktree_ref=str(Path(tempfile.gettempdir())),
        objective="Prove a dispatch-cap kill is reported as a timeout.",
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
        timeout_budget={"dispatch_seconds": dispatch_seconds, "poll_seconds": 30},
        requested_capabilities=("local_write",),
        telemetry_context={},
        provider_ref="claude-code",
        execution_profile_ref="worker-default",
        autonomy_authority=dict(AUTHORITY),
    )


class _Result:
    def __init__(
        self, *, stdout: str, exit_code: int, timed_out: bool, duration: float
    ) -> None:
        self.stdout = stdout
        self.stderr = ""
        self.exit_code = exit_code
        self.returncode = exit_code
        self.timed_out = timed_out
        self.duration_seconds = duration
        self.stdout_digest = "sha256:" + "1" * 64
        self.stderr_digest = "sha256:" + "2" * 64

    def to_evidence(self) -> dict[str, object]:
        return {"exit_code": self.exit_code, "timed_out": self.timed_out}


def _invoke(claude_result: _Result, dispatch_seconds: int = 1800) -> Any:
    provider = _load(PROVIDER, "claude_provider_l2p1c_test")
    git_probe = _Result(stdout="", exit_code=0, timed_out=False, duration=0.0)

    def _fake_run_argv(argv, **_kwargs):
        return claude_result if argv and argv[0] == "claude" else git_probe

    workspace = Path(tempfile.mkdtemp())
    with patch.object(provider, "run_argv", _fake_run_argv):
        return provider.ClaudeCodeProvider(workspace, workspace).invoke(
            _request(dispatch_seconds)
        )


class ClaudeDispatchTimeoutClassificationTests(unittest.TestCase):
    def test_a_dispatch_cap_kill_is_a_timeout_not_malformed_output(self) -> None:
        # What the cap leaves behind: SIGTERM exit, empty (unparseable) stdout.
        killed = _Result(stdout="", exit_code=-15, timed_out=True, duration=1800.4)
        invocation = _invoke(killed, dispatch_seconds=1800)
        self.assertEqual(invocation.status, "FAIL")
        self.assertEqual(invocation.adapter_error_code, DISPATCH_TIMEOUT)
        self.assertNotEqual(invocation.adapter_error_code, "MALFORMED_HOST_OUTPUT")
        timeout = invocation.evidence[0]["dispatch_timeout"]
        self.assertEqual(timeout["dispatch_seconds"], 1800)
        self.assertEqual(timeout["elapsed_seconds"], 1800.4)
        self.assertIn("1800s", timeout["message"])
        self.assertIn("1800.4s", timeout["message"])
        error = invocation.result.errors[0]
        self.assertEqual(error["dispatch_timeout"], timeout)

    def test_a_kill_with_partial_json_is_still_a_timeout(self) -> None:
        killed = _Result(stdout='{"type": "res', exit_code=-9, timed_out=True, duration=60.0)
        self.assertEqual(_invoke(killed, 60).adapter_error_code, DISPATCH_TIMEOUT)

    def test_genuinely_malformed_output_is_still_malformed(self) -> None:
        malformed = _Result(stdout="not json", exit_code=1, timed_out=False, duration=3.0)
        invocation = _invoke(malformed)
        self.assertEqual(invocation.status, "FAIL")
        self.assertEqual(invocation.adapter_error_code, "MALFORMED_HOST_OUTPUT")
        self.assertNotIn("dispatch_timeout", invocation.evidence[0])

    def test_a_host_failure_is_still_a_host_failure(self) -> None:
        failed = _Result(
            stdout='{"type": "result", "is_error": true, "result": "x"}',
            exit_code=1,
            timed_out=False,
            duration=3.0,
        )
        self.assertEqual(_invoke(failed).adapter_error_code, "HOST_EXECUTION_FAILED")


class _Runtime:
    def __init__(self, record: dict[str, Any]) -> None:
        self.record = record

    def load(self, _dispatch_id: str) -> dict[str, Any]:
        return self.record


class _SyncAdapter:
    """A synchronous provider whose dispatch already reached a terminal FAIL."""

    def __init__(self, record: dict[str, Any]) -> None:
        self.execution_profile = {"timeout_budget": {"dispatch_seconds": 1800, "poll_seconds": 30}}
        self.runtime = _Runtime(record)
        self.status_calls = 0

    def status(self, _dispatch_id: str) -> Any:  # pragma: no cover - must not be called
        self.status_calls += 1
        raise AssertionError("a terminal dispatch is never polled")


class RunnerTimeoutReportingTests(unittest.TestCase):
    def test_synchronous_dispatch_timeout_is_classified_as_a_timeout(self) -> None:
        evidence = dispatch_timeout_evidence(1800, 1800.4)
        adapter = _SyncAdapter(
            {
                "error_codes": {"adapter": DISPATCH_TIMEOUT, "canonical": None},
                "evidence": [{"type": "claude_code_execution", "dispatch_timeout": evidence}],
            }
        )
        outcome = run_to_terminal(adapter, "dispatch-1", "FAIL")
        self.assertTrue(outcome.timed_out)
        self.assertEqual(outcome.termination, "confirmed")
        self.assertEqual(outcome.timeout, evidence)
        self.assertEqual(outcome.to_dict()["timeout"]["dispatch_seconds"], 1800)
        failure_class, reason = classify_outcome(outcome)
        self.assertEqual(reason, "peer_execution_timeout")
        self.assertNotIn("provider_status_fail", reason)
        self.assertEqual(adapter.status_calls, 0)

    def test_an_ordinary_failure_is_still_provider_status_fail(self) -> None:
        adapter = _SyncAdapter(
            {"error_codes": {"adapter": "HOST_EXECUTION_FAILED"}, "evidence": []}
        )
        outcome = run_to_terminal(adapter, "dispatch-1", "FAIL")
        self.assertFalse(outcome.timed_out)
        self.assertIsNone(outcome.timeout)
        self.assertEqual(classify_outcome(outcome)[1], "provider_status_fail")

    def test_a_malformed_output_failure_is_not_turned_into_a_timeout(self) -> None:
        adapter = _SyncAdapter(
            {"error_codes": {"adapter": "MALFORMED_HOST_OUTPUT"}, "evidence": []}
        )
        outcome = run_to_terminal(adapter, "dispatch-1", "FAIL")
        self.assertFalse(outcome.timed_out)
        self.assertEqual(classify_outcome(outcome)[1], "provider_status_fail")

    def test_a_polled_timeout_names_its_cap(self) -> None:
        class _Receipt:
            status = "RUNNING"

            def to_dict(self) -> dict[str, str]:
                return {"status": self.status}

        class _Cancelled(_Receipt):
            status = "CANCELLED"

        class _Polled:
            execution_profile = {"timeout_budget": {"dispatch_seconds": 1, "poll_seconds": 1}}

            def status(self, _dispatch_id: str) -> _Receipt:
                return _Receipt()

            def cancel(self, _dispatch_id: str) -> _Cancelled:
                return _Cancelled()

        outcome = run_to_terminal(_Polled(), "dispatch-2", "RUNNING")
        self.assertTrue(outcome.timed_out)
        self.assertEqual(outcome.timeout["code"], DISPATCH_TIMEOUT)
        self.assertEqual(outcome.timeout["dispatch_seconds"], 1)
        self.assertGreaterEqual(outcome.timeout["elapsed_seconds"], 1)


class ValidationTimeoutSingleSourceTests(unittest.TestCase):
    def test_run_campaign_takes_the_controller_default(self) -> None:
        exec_env = _load(EXEC_ENV, "pec.exec_env")
        run_campaign = _load(RUN_CAMPAIGN, "run_campaign_l2p1c_test")
        self.assertEqual(run_campaign.VALIDATION_TIMEOUT_S, exec_env.DEFAULT_VALIDATION_TIMEOUT_S)

    def test_run_campaign_declares_no_literal_of_its_own(self) -> None:
        tree = ast.parse(RUN_CAMPAIGN.read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            targets = (
                node.targets
                if isinstance(node, ast.Assign)
                else [node.target]
                if isinstance(node, ast.AnnAssign)
                else []
            )
            for target in targets:
                if isinstance(target, ast.Name) and target.id == "VALIDATION_TIMEOUT_S":
                    self.assertNotIsInstance(
                        node.value,
                        ast.Constant,
                        "VALIDATION_TIMEOUT_S must resolve from pec.exec_env, not a literal",
                    )


if __name__ == "__main__":  # pragma: no cover
    unittest.main()
