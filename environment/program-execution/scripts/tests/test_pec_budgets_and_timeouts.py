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
import os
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
    def __init__(self, *, stdout: str, exit_code: int, timed_out: bool, duration: float) -> None:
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
        return provider.ClaudeCodeProvider(workspace, workspace).invoke(_request(dispatch_seconds))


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


TEMPLATE_SOURCE = PE_ROOT / "templates/campaign-source-v2/CAMPAIGN_SOURCE.yaml"
SOURCE_SCHEMA = PE_ROOT / "core/shared/schemas/campaign-source.schema.json"
INPUT_CHECKER = PE_ROOT / "scripts/campaign_input.py"
PE_WORKER = PE_ROOT / "scripts/pe_worker.py"
#: Values real campaigns had to sed in (PATCH_LEDGER A1, A2, A4).
PATCH_LEDGER_VALUES = {
    "task_budget_minutes": 90,
    "validation_timeout_seconds": 1500,
    "dispatch_seconds": 3600,
}


def _loader() -> Any:
    from peer_execution.imports import pe_script

    return pe_script("provider_loader")


def _template() -> dict[str, Any]:
    import yaml

    return yaml.safe_load(TEMPLATE_SOURCE.read_text(encoding="utf-8"))


def _check_input(document: dict[str, Any]) -> tuple[int, str]:
    """Run the real `--check-input` entry on a temporary source document."""
    import contextlib
    import io

    import yaml

    module = _load(INPUT_CHECKER, "campaign_input_l2p1c_test")
    with tempfile.TemporaryDirectory() as raw:
        path = Path(raw) / "SOURCE.yaml"
        path.write_text(yaml.safe_dump(document, sort_keys=False), encoding="utf-8")
        buffer = io.StringIO()
        with contextlib.redirect_stdout(buffer):
            code = module.main([str(path)])
    return code, buffer.getvalue()


def _write_budgets(workspace: Path, campaign: dict[str, int], tasks: dict[str, Any]) -> None:
    loader = _loader()
    loader.write_resolved_budgets(
        workspace,
        {"schema": loader.RESOLVED_BUDGETS_SCHEMA, "campaign": campaign, "tasks": tasks},
    )


class BudgetCeilingTests(unittest.TestCase):
    def test_ceilings_admit_the_values_campaigns_had_to_sed_in(self) -> None:
        ceilings = _loader().budget_ceilings()
        for key, value in PATCH_LEDGER_VALUES.items():
            with self.subTest(budget=key):
                self.assertGreaterEqual(ceilings[key], value)

    def test_schema_maxima_are_the_registry_ceilings(self) -> None:
        import json

        schema = json.loads(SOURCE_SCHEMA.read_text(encoding="utf-8"))
        properties = schema["$defs"]["budgets"]["properties"]
        maxima = {key: spec["maximum"] for key, spec in properties.items()}
        self.assertEqual(maxima, _loader().budget_ceilings())

    def test_check_input_accepts_declared_budgets_within_the_ceiling(self) -> None:
        document = _template()
        document["program"]["budgets"] = dict(PATCH_LEDGER_VALUES)
        document["tasks"][0]["budgets"] = {"dispatch_seconds": 3600}
        code, output = _check_input(document)
        self.assertEqual(code, 0, output)

    def test_check_input_refuses_a_value_above_its_ceiling_naming_it(self) -> None:
        for key, ceiling in _loader().budget_ceilings().items():
            for scope in ("program", "task"):
                with self.subTest(budget=key, scope=scope):
                    document = _template()
                    target = document["program"] if scope == "program" else document["tasks"][0]
                    target["budgets"] = {key: ceiling + 1}
                    code, output = _check_input(document)
                    self.assertNotEqual(code, 0)
                    self.assertIn(f"maximum of {ceiling}", output)
                    self.assertIn(key, output)

    def test_check_input_refuses_an_unknown_budget(self) -> None:
        document = _template()
        document["program"]["budgets"] = {"dispatch_minutes": 10}
        code, output = _check_input(document)
        self.assertNotEqual(code, 0)
        self.assertIn("dispatch_minutes", output)

    def test_absent_budgets_keep_todays_defaults(self) -> None:
        run_campaign = _load(RUN_CAMPAIGN, "run_campaign_l2p1c_defaults")
        resolved = _loader().resolve_campaign_budgets(
            _template(), defaults=run_campaign.budget_defaults()
        )
        self.assertEqual(
            resolved["campaign"], {"task_budget_minutes": 15, "validation_timeout_seconds": 300}
        )
        self.assertNotIn("dispatch_seconds", resolved["campaign"])

    def test_task_value_overrides_campaign_value_overrides_default(self) -> None:
        document = _template()
        document["program"]["budgets"] = {"task_budget_minutes": 45}
        task_id = document["tasks"][0]["id"]
        document["tasks"][0]["budgets"] = {"task_budget_minutes": 90, "dispatch_seconds": 3600}
        resolved = _loader().resolve_campaign_budgets(
            document, defaults={"task_budget_minutes": 15, "validation_timeout_seconds": 300}
        )
        self.assertEqual(resolved["campaign"]["task_budget_minutes"], 45)
        self.assertEqual(resolved["tasks"][task_id]["task_budget_minutes"], 90)
        self.assertEqual(resolved["tasks"][task_id]["dispatch_seconds"], 3600)
        self.assertEqual(resolved["tasks"][task_id]["validation_timeout_seconds"], 300)

    def test_resolver_refuses_a_value_above_the_ceiling(self) -> None:
        loader = _loader()
        document = _template()
        document["program"]["budgets"] = {"dispatch_seconds": 7201}
        with self.assertRaisesRegex(loader.BudgetError, "governed ceiling 7200"):
            loader.resolve_campaign_budgets(document, defaults={})

    def test_runtime_refuses_rather_than_ignores_an_unappliable_budget(self) -> None:
        """E6: a resolved file above the ceiling (e.g. edited by hand) fails loudly."""
        loader = _loader()
        with tempfile.TemporaryDirectory() as raw:
            _write_budgets(Path(raw), {"dispatch_seconds": 99_999}, {})
            with self.assertRaisesRegex(loader.BudgetError, "exceeds the governed ceiling"):
                loader.task_budgets(Path(raw), "TASK-001")


class DispatchCapAppliedTests(unittest.TestCase):
    def _adapter(self, overrides: dict[str, Any]) -> Any:
        from peer_execution.execution import PeerExecutionAdapter

        adapter = PeerExecutionAdapter.__new__(PeerExecutionAdapter)
        adapter.execution_profile = {
            "timeout_budget": {"dispatch_seconds": 1800, "poll_seconds": 30}
        }
        adapter.dispatch_overrides = overrides
        return adapter

    def test_declared_cap_reaches_the_request_budget(self) -> None:
        adapter = self._adapter({"campaign": 2400, "tasks": {"TASK-001": 3600}})
        self.assertEqual(adapter.timeout_budget_for("TASK-001")["dispatch_seconds"], 3600)
        self.assertEqual(adapter.timeout_budget_for("TASK-002")["dispatch_seconds"], 2400)
        self.assertEqual(adapter.timeout_budget_for("TASK-002")["poll_seconds"], 30)

    def test_no_declaration_keeps_the_profile_cap(self) -> None:
        budget = self._adapter({}).timeout_budget_for("TASK-001")
        self.assertEqual(budget["dispatch_seconds"], 1800)

    def test_loader_hands_the_resolved_cap_to_the_adapter(self) -> None:
        with tempfile.TemporaryDirectory() as raw:
            workspace = Path(raw)
            _write_budgets(
                workspace, {"task_budget_minutes": 15}, {"TASK-001": {"dispatch_seconds": 3600}}
            )
            overrides = _loader()._dispatch_overrides(workspace / "runtime" / "peer-execution")
        self.assertEqual(overrides, {"tasks": {"TASK-001": 3600}})

    def test_poller_uses_the_dispatched_request_cap(self) -> None:
        from peer_execution import runner

        class _Runtime:
            def load(self, _dispatch_id: str) -> dict[str, Any]:
                budget = {"dispatch_seconds": 3600, "poll_seconds": 30}
                return {"canonical_execution_request": {"timeout_budget": budget}}

        class _Adapter:
            execution_profile = {"timeout_budget": {"dispatch_seconds": 1800, "poll_seconds": 30}}
            runtime = _Runtime()

        budget = runner._dispatched_timeout_budget(_Adapter(), "dispatch-3")
        self.assertEqual(budget["dispatch_seconds"], 3600)


class WorkerTimeoutTests(unittest.TestCase):
    def setUp(self) -> None:
        self.worker = _load(PE_WORKER, "pe_worker_l2p1c_test")
        self.tempdir = tempfile.TemporaryDirectory()
        self.workspace = Path(self.tempdir.name)

    def tearDown(self) -> None:
        self.tempdir.cleanup()

    def _env(self, value: str | None) -> Any:
        env = {k: v for k, v in os.environ.items() if k != self.worker.WORKER_TIMEOUT_ENV}
        if value is not None:
            env[self.worker.WORKER_TIMEOUT_ENV] = value
        return patch.dict("os.environ", env, clear=True)

    def test_declared_dispatch_seconds_is_the_worker_cap(self) -> None:
        _write_budgets(self.workspace, {}, {"TASK-001": {"dispatch_seconds": 3600}})
        with self._env(None):
            self.assertEqual(self.worker.worker_timeout_s(self.workspace, "TASK-001"), 3600)

    def test_absent_declaration_keeps_the_default(self) -> None:
        with self._env(None):
            self.assertEqual(
                self.worker.worker_timeout_s(self.workspace, "TASK-001"),
                self.worker.DEFAULT_WORKER_TIMEOUT_S,
            )

    def test_environment_may_only_lower_the_cap(self) -> None:
        _write_budgets(self.workspace, {}, {"TASK-001": {"dispatch_seconds": 3600}})
        with self._env("600"):
            self.assertEqual(self.worker.worker_timeout_s(self.workspace, "TASK-001"), 600)
        with self._env("99999"):
            self.assertEqual(self.worker.worker_timeout_s(self.workspace, "TASK-001"), 3600)
        with self._env("soon"), self.assertRaises(self.worker.WorkerError):
            self.worker.worker_timeout_s(self.workspace, "TASK-001")


class ValidationBudgetCarriedToControllerTests(unittest.TestCase):
    def setUp(self) -> None:
        self.exec_env = _load(EXEC_ENV, "pec.exec_env")

    def _env(self, value: str | None) -> Any:
        name = self.exec_env.VALIDATION_TIMEOUT_ENV
        env = {k: v for k, v in os.environ.items() if k != name}
        if value is not None:
            env[name] = value
        return patch.dict("os.environ", env, clear=True)

    def test_controller_side_applies_the_declared_validation_budget(self) -> None:
        with self._env("1500"):
            self.assertEqual(self.exec_env.validation_timeout_s(), 1500)

    def test_controller_side_default_without_a_declaration(self) -> None:
        with self._env(None):
            self.assertEqual(
                self.exec_env.validation_timeout_s(), self.exec_env.DEFAULT_VALIDATION_TIMEOUT_S
            )

    def test_a_malformed_declaration_is_refused_not_ignored(self) -> None:
        with self._env("-5"), self.assertRaises(ValueError):
            self.exec_env.validation_timeout_s()

    def test_pec_verify_receives_the_task_budget(self) -> None:
        run_campaign = _load(RUN_CAMPAIGN, "run_campaign_l2p1c_verify")
        captured: dict[str, Any] = {}

        class _Done:
            returncode = 0
            stdout = "{}"
            stderr = ""

        def _fake_run_cmd(cmd, *, timeout, env=None, cwd=None):
            captured.update(timeout=timeout, env=env)
            return _Done()

        with tempfile.TemporaryDirectory() as raw:
            workspace = Path(raw)
            _write_budgets(
                workspace,
                {"validation_timeout_seconds": 300},
                {"TASK-001": {"validation_timeout_seconds": 1500}},
            )
            with patch.object(run_campaign, "run_cmd", _fake_run_cmd):
                run_campaign.pec_cmd(workspace, "verify", "TASK-001")
        self.assertEqual(captured["env"]["L9_PE_VALIDATION_TIMEOUT_S"], "1500")
        # No rendered contract here, so the outer budget is the single-command one.
        self.assertEqual(captured["timeout"], 1500)


if __name__ == "__main__":  # pragma: no cover
    unittest.main()
