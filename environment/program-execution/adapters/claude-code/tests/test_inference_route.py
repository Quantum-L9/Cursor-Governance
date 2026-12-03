"""Host-local inference route (ADR-0020): DeepSeek through Claude Code, key bound in-process."""

from __future__ import annotations

import hashlib
import importlib.util
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

_SUBSYSTEM = Path(__file__).resolve().parents[3]
if str(_SUBSYSTEM) not in sys.path:
    sys.path.insert(0, str(_SUBSYSTEM))

from peer_execution import inference_route as ir  # noqa: E402

SENTINEL = "sk-test-sentinel-not-a-real-key"
ROUTE = {
    "schema": ir.SCHEMA,
    "providers": {
        "claude-code-direct": {
            "env": {
                "ANTHROPIC_BASE_URL": "https://api.deepseek.com/anthropic",
                "ANTHROPIC_MODEL": "deepseek-v4-pro[1m]",
            },
            "credential": {"name": "DEEPSEEK_API_KEY", "env": "ANTHROPIC_AUTH_TOKEN"},
            "clear_env": ["ANTHROPIC_API_KEY", "CLAUDE_CODE_OAUTH_TOKEN"],
        }
    },
}


def _bound(name: str) -> str | None:
    return SENTINEL if name == "DEEPSEEK_API_KEY" else None


def _unbound(name: str) -> str | None:
    return None


class RouteFileCase(unittest.TestCase):
    def setUp(self) -> None:
        self._dir = tempfile.TemporaryDirectory()
        self.addCleanup(self._dir.cleanup)
        self.route_path = Path(self._dir.name) / "route.json"

    def write(self, document: object) -> dict[str, str]:
        self.route_path.write_text(json.dumps(document), encoding="utf-8")
        return {ir.ROUTE_VARIABLE: str(self.route_path)}


class InferenceRouteModuleTests(RouteFileCase):
    def test_no_route_variable_means_no_route(self) -> None:
        self.assertIsNone(ir.load_route("claude-code-direct", {}))

    def test_route_for_another_provider_does_not_apply(self) -> None:
        self.assertIsNone(ir.load_route("codex-direct", self.write(ROUTE)))

    def test_worker_environment_carries_route_and_credential(self) -> None:
        route = ir.load_route("claude-code-direct", self.write(ROUTE))
        assert route is not None
        env = ir.worker_environment(route, bind=_bound)
        self.assertEqual(env["ANTHROPIC_BASE_URL"], "https://api.deepseek.com/anthropic")
        self.assertEqual(env["ANTHROPIC_MODEL"], "deepseek-v4-pro[1m]")
        self.assertEqual(env["ANTHROPIC_AUTH_TOKEN"], SENTINEL)
        self.assertEqual(env["ANTHROPIC_API_KEY"], "")
        self.assertEqual(env["CLAUDE_CODE_OAUTH_TOKEN"], "")

    def test_unbound_credential_blocks_and_never_falls_back(self) -> None:
        route = ir.load_route("claude-code-direct", self.write(ROUTE))
        assert route is not None
        self.assertFalse(ir.credential_bound(route, bind=_unbound))
        with self.assertRaisesRegex(ir.InferenceRouteUnbound, "DEEPSEEK_API_KEY"):
            ir.worker_environment(route, bind=_unbound)

    def test_metadata_names_backend_without_the_value(self) -> None:
        route = ir.load_route("claude-code-direct", self.write(ROUTE))
        assert route is not None
        metadata = route.metadata()
        self.assertEqual(metadata["route_host"], "api.deepseek.com")
        self.assertEqual(metadata["route_credential"], "DEEPSEEK_API_KEY")
        self.assertNotIn(SENTINEL, json.dumps(metadata))

    def test_route_cannot_name_an_arbitrary_secret(self) -> None:
        bad = json.loads(json.dumps(ROUTE))
        bad["providers"]["claude-code-direct"]["credential"]["name"] = "GITHUB_TOKEN"
        with self.assertRaisesRegex(ir.InferenceRouteError, "credential must be"):
            ir.load_route("claude-code-direct", self.write(bad))

    def test_route_cannot_carry_a_secret_or_reconfigure_the_worker(self) -> None:
        for key in ("ANTHROPIC_AUTH_TOKEN", "L9_PE_WORKER", "CLAUDE_CONFIG_DIR"):
            bad = json.loads(json.dumps(ROUTE))
            bad["providers"]["claude-code-direct"]["env"][key] = "x"
            with self.subTest(key=key), self.assertRaisesRegex(ir.InferenceRouteError, "env keys"):
                ir.load_route("claude-code-direct", self.write(bad))

    def test_malformed_route_fails_closed(self) -> None:
        for document in ({"schema": "other"}, {"schema": ir.SCHEMA}, [1]):
            with self.subTest(document=document), self.assertRaises(ir.InferenceRouteError):
                ir.load_route("claude-code-direct", self.write(document))
        with self.assertRaises(ir.InferenceRouteError):
            ir.load_route("claude-code-direct", {ir.ROUTE_VARIABLE: "/nonexistent/route.json"})


class ProviderRouteTests(RouteFileCase):
    def _provider(self):
        path = Path(__file__).resolve().parents[1] / "provider.py"
        spec = importlib.util.spec_from_file_location("claude_provider_route_test", path)
        if spec is None or spec.loader is None:
            self.fail(f"cannot load provider: {path}")
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        return module

    def _request(self):
        from peer_execution.context import build_context_manifest
        from peer_execution.permissions import resolve_permission_profile
        from peer_execution.provider import CanonicalExecutionRequest

        contract = {
            "task_id": "task-1",
            "program_digest": "a" * 64,
            "contract_digest": "b" * 64,
            "base_sha": "c" * 40,
            "worktree": "/tmp/w",
            "objective": "read only probe",
            "writable_paths": ["src/**"],
            "validation_commands": ["git diff --check"],
            "required_evidence_ids": [],
            "requested_actions": ["inspect"],
        }
        manifest = build_context_manifest(contract)
        return CanonicalExecutionRequest(
            execution_id="exec-route",
            task_id="task-1",
            program_lock_digest="a" * 64,
            rendered_contract_digest="b" * 64,
            worktree_ref=self._dir.name,
            objective="read only probe",
            context_manifest_ref="/tmp/context.json",
            context_manifest_digest=str(manifest["manifest_digest"]),
            rendered_contract=dict(manifest["rendered_contract"]),
            worker_instruction=str(manifest["worker_instruction"]),
            permission_profile_ref="repo-local-bounded",
            permission_profile=resolve_permission_profile("repo-local-bounded", ["inspect"]),
            inference_budget={},
            timeout_budget={"dispatch_seconds": 60, "poll_seconds": 30},
            requested_capabilities=("inspect",),
            telemetry_context={"provider_ref": "claude-code-direct"},
            provider_ref="claude-code-direct",
            execution_profile_ref="worker-default",
        )

    def _fake_result(self):
        from peer_execution.subprocess_runner import CommandResult

        stdout = json.dumps({"type": "result", "subtype": "success", "result": {}})
        digest = "sha256:" + hashlib.sha256(stdout.encode()).hexdigest()
        return CommandResult(
            argv=("claude",),
            executable="/usr/bin/claude",
            exit_code=0,
            stdout=stdout,
            stderr="",
            stdout_digest=digest,
            stderr_digest=digest,
            duration_seconds=1.0,
            timed_out=False,
            environment_fingerprint="sha256:test",
        )

    def test_probe_blocks_when_route_credential_is_unbound(self) -> None:
        module = self._provider()
        repo_root = Path(__file__).resolve().parents[5]
        provider = module.ClaudeCodeProvider(self._dir.name, repo_root)
        with (
            patch.dict("os.environ", self.write(ROUTE)),
            patch.object(ir, "_default_binder", return_value=_unbound),
        ):
            probe = provider.probe(None)
        self.assertEqual(probe.status, "BLOCKED")
        self.assertIn("DEEPSEEK_API_KEY", str(probe.blocked_reason))
        metadata = next(e for e in probe.evidence if e["type"] == "provider_metadata")
        self.assertEqual(metadata["backend_mode"], "custom_anthropic_compatible")
        self.assertEqual(metadata["model_hint"], "deepseek-v4-pro[1m]")

    def test_invoke_hands_the_credential_to_the_worker_env_only(self) -> None:
        module = self._provider()
        repo_root = Path(__file__).resolve().parents[5]
        provider = module.ClaudeCodeProvider(self._dir.name, repo_root)
        with (
            patch.dict("os.environ", self.write(ROUTE)),
            patch.object(ir, "_default_binder", return_value=_bound),
            patch.object(module, "run_argv", return_value=self._fake_result()) as run,
        ):
            import os

            invocation = provider.invoke(self._request())
            self.assertNotIn(SENTINEL, os.environ.values())
        argv, kwargs = run.call_args.args[0], run.call_args.kwargs
        self.assertNotIn(SENTINEL, " ".join(argv))
        environment = kwargs["environment"]
        self.assertEqual(environment["ANTHROPIC_AUTH_TOKEN"], SENTINEL)
        self.assertEqual(environment["ANTHROPIC_MODEL"], "deepseek-v4-pro[1m]")
        self.assertEqual(environment["L9_PE_WORKER"], "1")
        self.assertNotIn(SENTINEL, self.route_path.read_text(encoding="utf-8"))
        self.assertNotIn(SENTINEL, repr(invocation))

    def test_invoke_without_route_leaves_backend_alone(self) -> None:
        module = self._provider()
        repo_root = Path(__file__).resolve().parents[5]
        provider = module.ClaudeCodeProvider(self._dir.name, repo_root)
        with (
            patch.dict("os.environ", {ir.ROUTE_VARIABLE: ""}),
            patch.object(module, "run_argv", return_value=self._fake_result()) as run,
        ):
            provider.invoke(self._request())
        environment = run.call_args.kwargs["environment"]
        self.assertNotIn("ANTHROPIC_AUTH_TOKEN", environment)
        self.assertNotIn("ANTHROPIC_BASE_URL", environment)


if __name__ == "__main__":
    unittest.main()
