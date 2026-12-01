#!/usr/bin/env python3
"""Manus adapter tests: shared binding, identity, and governance MCP boundary."""

from __future__ import annotations

import importlib
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import yaml

ADAPTER = Path(__file__).resolve().parents[1]
REPOSITORY = ADAPTER.parents[3]
sys.path.insert(0, str(ADAPTER))

validator = importlib.import_module("validate_manus_adapter")


class ManusAdapterContractTests(unittest.TestCase):
    def test_pack_passes_its_structural_validator(self) -> None:
        self.assertEqual(validator.validate(REPOSITORY), [])

    def test_a_non_canonical_actor_ref_is_rejected(self) -> None:
        """Only the exact canonical coordinate names Manus (rule 64)."""
        real = validator._load_yaml

        def malformed(path: Path) -> dict:
            data = real(path)
            if path.name == "agent_registry.yaml":
                data["agents"]["manus"]["actor_ref"] = "anything#manus"
            return data

        from unittest import mock

        with mock.patch.object(validator, "_load_yaml", malformed):
            errors = validator.validate(REPOSITORY)
        self.assertIn("environment L9_MEMORY_AGENT_ID='manus', expected None", errors)

    def test_bootstrap_states_the_repository_authority_order(self) -> None:
        bootstrap = (ADAPTER / "session_bootstrap.md").read_text(encoding="utf-8")
        self.assertEqual(validator.authority_order_errors(bootstrap), [])
        self.assertEqual(
            validator.AUTHORITY_ORDER,
            ("CANONICAL_LAW.md", "ops/autonomy/surface_profile.yaml", "AGENTS.md", "SKILL.md"),
        )

    def test_authority_order_check_rejects_agents_before_the_surface_profile(self) -> None:
        # Regression for the audited defect: every marker was present, but
        # AGENTS.md was placed ahead of the Autonomy Surface Profile SSOT.
        # The exact shape of the audited paragraph: the profile is named only
        # after AGENTS.md and SKILL.md, inside the same paragraph.
        swapped = (
            "Apply authority in this order: `CANONICAL_LAW.md`, then `AGENTS.md`, then the\n"
            "applicable `SKILL.md`, then this document.\n"
            "The shared autonomy policy is `ops/autonomy/surface_profile.yaml`.\n"
        )
        errors = validator.authority_order_errors(swapped)
        self.assertEqual(len(errors), 1)
        self.assertIn("authority order is wrong", errors[0])

        omitted = (
            "Apply authority in this order: `CANONICAL_LAW.md`, then `AGENTS.md`, then the\n"
            "applicable `SKILL.md`, then this document.\n"
            "\n"
            "The shared autonomy policy is `ops/autonomy/surface_profile.yaml`.\n"
        )
        errors = validator.authority_order_errors(omitted)
        self.assertEqual(len(errors), 1)
        self.assertIn("omits ops/autonomy/surface_profile.yaml", errors[0])

        reordered = (
            "Apply authority in this order: `CANONICAL_LAW.md`, then `AGENTS.md`, then\n"
            "`ops/autonomy/surface_profile.yaml`, then the applicable `SKILL.md`.\n"
        )
        errors = validator.authority_order_errors(reordered)
        self.assertEqual(len(errors), 1)
        self.assertIn("authority order is wrong", errors[0])

        missing_sentence = "The shared autonomy policy is `ops/autonomy/surface_profile.yaml`.\n"
        self.assertEqual(len(validator.authority_order_errors(missing_sentence)), 1)

    def test_environment_identity_derives_from_the_registry(self) -> None:
        environment = (ADAPTER / "environment.env.example").read_text(encoding="utf-8")
        self.assertIn("L9_GOVERNANCE_SURFACE=manus", environment)
        self.assertIn("USER_ID=manus_agent", environment)
        self.assertIn("L9_MEMORY_AGENT_ID=manus", environment)
        self.assertIn("L9_MEMORY_SOURCE=manus", environment)
        self.assertNotIn("GRAPHITI_MCP_URL=", environment)
        self.assertNotIn("GRAPHITI_MCP_TOKEN=", environment)
        self.assertNotIn("INFISICAL_CLIENT_SECRET=", environment)

    def test_mcp_carrier_declares_the_bounded_memory_lifecycle_boundary(self) -> None:
        connector = json.loads((ADAPTER / "mcp-connector.json").read_text(encoding="utf-8"))
        self.assertEqual(connector["transport"], "streamable-http")
        self.assertEqual(connector["endpoint_path"], "/mcp")
        self.assertEqual(connector["health_path"], "/health")
        self.assertEqual(
            connector["memory"],
            {
                "agent_lane": "hosted-native-oauth-streamable-http",
                "lifecycle": "bearer-protected-status-compatibility-stubs",
                "startup": "health-only-on-demand-no-write-precondition",
                "fallback": "fail-closed-no-local-operator-identity",
            },
        )
        self.assertTrue(connector["safety"]["no_shell"])
        self.assertTrue(connector["safety"]["no_credentials"])
        self.assertTrue(connector["safety"]["no_arbitrary_file_access"])
        self.assertTrue(connector["safety"]["no_repository_write_tools"])
        self.assertNotIn("mcpServers", connector)
        self.assertNotIn("url", connector)
        self.assertNotIn("headers", connector)

    def test_memory_mcp_carrier_is_the_hosted_native_oauth_client(self) -> None:
        connector = json.loads((ADAPTER / "memory-mcp-connector.json").read_text(encoding="utf-8"))
        onboarding = yaml.safe_load(
            (REPOSITORY / "ops/config/memory-auth0-onboarding.yaml").read_text(encoding="utf-8")
        )
        client = onboarding["clients"]["manus-native"]
        self.assertEqual(connector["name"], "l9-memory-manus")
        self.assertEqual(connector["transport"], "streamable-http")
        authentication = connector["authentication"]
        self.assertEqual(authentication["mode"], "oauth2-authorization-code-pkce")
        self.assertEqual(authentication["registration"], "manus-native")
        self.assertEqual(authentication["client_id"], client["client_id"])
        self.assertEqual(authentication["client_type"], "public")
        self.assertEqual(authentication["pkce"], "S256")
        self.assertEqual(authentication["client_secret"], "forbidden")
        self.assertEqual(authentication["issuer_url"], onboarding["issuer"]["issuer_url"])
        self.assertEqual(authentication["scopes"], onboarding["scopes"])
        self.assertEqual([authentication["redirect_uri"]], client["redirect_uris"])
        self.assertEqual(
            connector["resource"]["identifier_ref"],
            "ops/config/memory-auth0-onboarding.yaml#resource.identifier",
        )
        self.assertEqual(
            connector["manus_form"]["sign_in_form_shape"], "UNKNOWN (vendor docs silent)"
        )
        # The production actor binding is held for the operator: the adapter says so.
        self.assertEqual(connector["actor_admission"], {"status": "UNBOUND", "evidence": None})
        self.assertEqual(connector["readiness"]["status"], "READ_ONLY_UNTIL_ACTOR_BOUND")
        self.assertEqual(connector["readiness"]["writes"], "refused-by-server")
        self.assertEqual(connector["readiness"]["live"], "UNKNOWN")
        self.assertTrue(connector["readiness"]["installable"])
        self.assertFalse(connector["readiness"]["coding_session_requires_memory"])
        self.assertEqual(set(connector["fallback"].values()), {"forbidden"})
        self.assertNotIn("command", connector)
        self.assertNotIn("authority_delivery", connector)
        self.assertNotIn("mcpServers", connector)
        self.assertNotIn("url", connector)
        self.assertNotIn("headers", connector)

    def test_native_infisical_carrier_is_local_and_secret_free(self) -> None:
        connector = json.loads(
            (ADAPTER / "infisical-mcp-connector.json").read_text(encoding="utf-8")
        )
        self.assertEqual(connector["name"], "l9-manus-infisical")
        self.assertEqual(connector["transport"], "stdio")
        self.assertEqual(connector["secret_delivery"], "encrypted-connector-env")
        self.assertNotIn("url", connector)
        self.assertNotIn("headers", connector)
        self.assertNotIn("env", connector)

    def test_installer_is_syntax_valid_and_validates_native_carrier(self) -> None:
        installer = ADAPTER / "install.sh"
        syntax = subprocess.run(
            ["bash", "-n", str(installer)],
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(syntax.returncode, 0, syntax.stderr)
        help_output = subprocess.run(
            ["bash", str(installer), "--help"],
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(help_output.returncode, 0, help_output.stderr)
        text = installer.read_text(encoding="utf-8")
        self.assertIn("validate_manus_adapter.py", text)
        self.assertIn("bootstrap_agent_environment.sh", text)
        self.assertIn("--surface manus", text)

    def test_mcp_launcher_uses_the_locked_interpreter(self) -> None:
        launcher = ADAPTER / "serve_mcp.sh"
        syntax = subprocess.run(
            ["bash", "-n", str(launcher)],
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(syntax.returncode, 0, syntax.stderr)
        text = launcher.read_text(encoding="utf-8")
        self.assertIn(".venv/bin/python", text)
        self.assertIn("mcp_server.py", text)
        self.assertNotIn("export_agent_assertion_env.sh", text)
        self.assertIn("${!L9_MEMORY_@}", text)

    def test_memory_mcp_launcher_fails_closed_without_signed_assertion(self) -> None:
        launcher = ADAPTER / "serve_memory_mcp.sh"
        syntax = subprocess.run(
            ["bash", "-n", str(launcher)],
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(syntax.returncode, 0, syntax.stderr)
        with tempfile.TemporaryDirectory() as isolated_home:
            result = subprocess.run(
                ["bash", str(launcher), "--governance", str(REPOSITORY)],
                capture_output=True,
                text=True,
                check=False,
                env={"HOME": isolated_home, "PATH": "/usr/bin:/bin"},
            )
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("RETIRED", result.stderr)
        self.assertIn("hosted-native", result.stderr)
        text = launcher.read_text(encoding="utf-8")
        for forbidden in (
            "l9-memory-server",
            "export_agent_assertion_env.sh",
            "mktemp",
            "materialize_memory_authority.py",
        ):
            self.assertNotIn(forbidden, text)

    def test_memory_mcp_renderer_matches_the_committed_connector(self) -> None:
        renderer = importlib.import_module("render_memory_mcp_connector")
        self.assertEqual(renderer.drift_errors(REPOSITORY), [])
        committed = json.loads((ADAPTER / "memory-mcp-connector.json").read_text(encoding="utf-8"))
        self.assertEqual(renderer.draft(REPOSITORY, committed["actor_admission"]), committed)
        # Byte-equal to the rendering, so --write never fights the JSON formatter.
        self.assertEqual(
            (ADAPTER / "memory-mcp-connector.json").read_text(encoding="utf-8"),
            renderer._render_text(committed),
        )

    def test_memory_mcp_renderer_refuses_authority_material(self) -> None:
        renderer = importlib.import_module("render_memory_mcp_connector")
        authority = {
            "agents_door_secret": "d" * 24,
            "agent_signing_keys": {"manus": "m" * 24},
        }
        with self.assertRaisesRegex(ValueError, "actor_admission"):
            renderer.draft(REPOSITORY, authority)

    def test_bound_admission_requires_an_operator_evidence_record(self) -> None:
        renderer = importlib.import_module("render_memory_mcp_connector")
        for admission in (
            {"status": "BOUND", "evidence": None},
            {"status": "BOUND", "evidence": {"recorded": "not-a-date", "reference": "x"}},
            {"status": "BOUND", "evidence": {"recorded": "2026-12-01", "reference": " "}},
            {"status": "UNBOUND", "evidence": {"recorded": "2026-12-01", "reference": "x"}},
            {"status": "ACTIVE", "evidence": None},
        ):
            with self.subTest(admission=admission):
                self.assertTrue(renderer.actor_admission_errors(admission))
                with self.assertRaises(ValueError):
                    renderer.draft(REPOSITORY, admission)
        bound = renderer.draft(
            REPOSITORY,
            {"status": "BOUND", "evidence": {"recorded": "2026-12-01", "reference": "op-record"}},
        )
        self.assertEqual(bound["readiness"]["status"], "ACTOR_BOUND_BY_OPERATOR_RECORD")
        self.assertEqual(bound["readiness"]["live"], "UNKNOWN")

    def test_memory_mcp_renderer_retired_flags_never_overwrite_an_output(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            destination = Path(temporary) / "l9-memory-manus.json"
            destination.write_text("{}\n", encoding="utf-8")
            destination.chmod(0o644)
            result = subprocess.run(
                [
                    sys.executable,
                    str(ADAPTER / "render_memory_mcp_connector.py"),
                    "--governance",
                    str(REPOSITORY),
                    "--output",
                    str(destination),
                ],
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(result.returncode, 2)
            self.assertIn("RETIRED", result.stderr)
            self.assertEqual(destination.stat().st_mode & 0o777, 0o644)
            self.assertEqual(destination.read_text(encoding="utf-8"), "{}\n")

    def test_installer_refuses_a_non_repository_before_bootstrapping(self) -> None:
        installer = ADAPTER / "install.sh"
        with tempfile.TemporaryDirectory() as workspace:
            result = subprocess.run(
                ["bash", str(installer), "--workspace", workspace, "--quiet"],
                capture_output=True,
                text=True,
                check=False,
            )
        self.assertEqual(result.returncode, 1)
        self.assertIn("not a git work tree", result.stderr)


if __name__ == "__main__":
    unittest.main()
