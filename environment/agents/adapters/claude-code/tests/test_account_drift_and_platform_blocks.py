#!/usr/bin/env python3
"""Account-field drift is detectable; platform blocks are classified, not faked.

Covers audit findings B-06, B-07, B-09, B-10, B-14 and acceptance tests
T-31 … T-38.

An agent cannot write the three account fields, so the goal is not repair but
DETECTION plus exact paste-ready text. And three findings are not repairable in
this repository at all — those must report a distinct non-success state rather
than being absorbed into a green banner or misreported as configuration gaps.
"""

from __future__ import annotations

import os
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ADAPTER = Path(__file__).resolve().parents[1]
REPO = ADAPTER.parents[3]
sys.path.insert(0, str(ADAPTER))
sys.path.insert(0, str(REPO / "ops" / "secrets"))
sys.path.insert(0, str(REPO / "ops" / "scripts"))

import probe_network_posture  # noqa: E402
from verify_account_env import (  # noqa: E402
    DELIBERATELY_ABSENT,
    PROHIBITED_PRESENT,
    RETIRED_ACCOUNT_FIELDS,
    RUNTIME_MANAGED,
    account_fields_markdown,
    compare,
    parse_env_example,
    retired_fields_present,
    retired_transport_present,
    run,
    setup_script_markdown,
    stub_revision_actual,
    stub_revision_expected,
    variables_field_markdown,
)

#: Exactly what the audit measured in the live runtime.
AUDITED_ENV = {
    "L9_AUTONOMY_MAX_PARALLEL": "4",
    "L9_AUTONOMY_MAX_MUTATION_LANES": "2",
    "L9_GOVERNANCE_SURFACE": "claude-code",
    # CLAUDE_CODE_MAX_CONCURRENT_SUBAGENTS absent. L9_CAPABILITY_BROKER_URL
    # is retired and must not appear in the expected set.
}


class AccountEnvDriftTests(unittest.TestCase):
    """T-32: each of the four B-07 deviations is caught individually."""

    def setUp(self) -> None:
        self.expected = parse_env_example()

    def _deviation(self, key: str, env: dict[str, str]) -> dict[str, str] | None:
        return next((d for d in compare(self.expected, env) if d["key"] == key), None)

    def test_retired_broker_url_is_not_expected(self) -> None:
        """Capability-broker experiment never shipped; absence is the contract."""
        self.assertNotIn("L9_CAPABILITY_BROKER_URL", self.expected)
        row = self._deviation("L9_CAPABILITY_BROKER_URL", AUDITED_ENV)
        self.assertIsNone(row)

    def test_missing_subagent_ceiling_is_caught(self) -> None:
        row = self._deviation("CLAUDE_CODE_MAX_CONCURRENT_SUBAGENTS", AUDITED_ENV)
        self.assertIsNotNone(row)
        self.assertEqual(row["expected"], "480")

    def test_cursor_default_parallelism_is_caught(self) -> None:
        row = self._deviation("L9_AUTONOMY_MAX_PARALLEL", AUDITED_ENV)
        self.assertIsNotNone(row)
        self.assertEqual((row["expected"], row["actual"]), ("480", "4"))

    def test_cursor_default_mutation_lanes_is_caught(self) -> None:
        row = self._deviation("L9_AUTONOMY_MAX_MUTATION_LANES", AUDITED_ENV)
        self.assertIsNotNone(row)
        self.assertEqual((row["expected"], row["actual"]), ("128", "2"))

    def test_a_matching_environment_reports_no_deviations(self) -> None:
        self.assertEqual(compare(self.expected, dict(self.expected)), [])

    def test_deliberately_absent_keys_are_never_reported_missing(self) -> None:
        """GH_TOKEN's absence is the contract, not drift."""
        for key in ("GH_TOKEN", "SONAR_TOKEN", "INFISICAL_CLIENT_SECRET", "GRAPHITI_MCP_URL"):
            self.assertNotIn(key, self.expected)
        self.assertIn("GRAPHITI_MCP_URL", DELIBERATELY_ABSENT)
        self.assertNotIn("GRAPHITI_MCP_URL", PROHIBITED_PRESENT)

    def test_retired_graphiti_url_is_flagged_but_is_not_a_credential(self) -> None:
        env = {**self.expected, "GRAPHITI_MCP_URL": "https://example.invalid/mcp"}
        self.assertEqual(retired_transport_present(env), ["GRAPHITI_MCP_URL"])
        result = run({**env, "L9_STUB_REVISION": stub_revision_expected()})
        self.assertEqual(result["retired_transport_present"], ["GRAPHITI_MCP_URL"])
        self.assertFalse(result["ok"])
        self.assertEqual(result["prohibited_present"], [])

    def test_retired_account_fields_are_flagged(self) -> None:
        """Leftover pastes that nothing reads fail the audit by name."""
        env = {
            **self.expected,
            "L9_STUB_REVISION": stub_revision_expected(),
            "L9_AUTONOMY_AUTONOMOUS_MERGE": "true",
            "L9_MEMORY_SOURCE": "claude-code",
        }
        self.assertEqual(
            retired_fields_present(env), ["L9_AUTONOMY_AUTONOMOUS_MERGE", "L9_MEMORY_SOURCE"]
        )
        result = run(env)
        self.assertEqual(
            result["retired_fields_present"], ["L9_AUTONOMY_AUTONOMOUS_MERGE", "L9_MEMORY_SOURCE"]
        )
        self.assertFalse(result["ok"])
        self.assertEqual(result["prohibited_present"], [])

    def test_identity_the_hooks_stamp_is_not_a_retired_field(self) -> None:
        """memory_state.bind_identity_env sets these itself; presence is not a paste."""
        for key in ("L9_MEMORY_AGENT_ID", "USER_ID"):
            self.assertNotIn(key, RETIRED_ACCOUNT_FIELDS)
        env = {
            **self.expected,
            "L9_STUB_REVISION": stub_revision_expected(),
            "L9_MEMORY_AGENT_ID": "claude-code",
            "USER_ID": "claude-code",
        }
        self.assertEqual(run(env)["retired_fields_present"], [])

    def test_retired_fields_are_never_expected(self) -> None:
        for key in RETIRED_ACCOUNT_FIELDS:
            self.assertNotIn(key, self.expected)

    def test_runtime_managed_keys_are_excluded(self) -> None:
        """The harness decrements spawn depth per nesting level; comparing it
        statically reports permanent drift no paste can fix."""
        self.assertIn("CLAUDE_CODE_MAX_SUBAGENT_SPAWN_DEPTH", RUNTIME_MANAGED)
        env = {**self.expected, "CLAUDE_CODE_MAX_SUBAGENT_SPAWN_DEPTH": "1"}
        self.assertEqual(compare(self.expected, env), [])


class StubRevisionTests(unittest.TestCase):
    """T-31: a pasted stub that predates HEAD is otherwise invisible."""

    def test_head_carries_a_revision(self) -> None:
        self.assertTrue(stub_revision_expected(), "setup.bootstrap.sh must stamp a revision")

    def test_mismatch_is_reported_with_both_revisions(self) -> None:
        result = run({**AUDITED_ENV, "L9_STUB_REVISION": "1999-01-01.0"})
        self.assertTrue(result["stub_drift"])
        self.assertEqual(result["stub_revision_actual"], "1999-01-01.0")
        self.assertEqual(result["stub_revision_expected"], stub_revision_expected())

    def test_unrecorded_revision_is_drift(self) -> None:
        """The audited state: a stub cached before the stamp existed.

        The premise is that no revision is recorded anywhere, so the session-env
        fallback has to be pointed at an absent file. Letting it read the real
        `~/.l9/cloud-session.env` made this pass only on a machine that has no
        such file — green in CI, red on any governed session that stamps one.
        """
        with tempfile.TemporaryDirectory() as tmp:
            absent = Path(tmp) / "absent.env"
            self.assertEqual(stub_revision_actual({}, absent), "")
            result = run(dict(AUDITED_ENV), session_env=absent)
        self.assertTrue(result["stub_drift"])
        self.assertEqual(result["stub_revision_actual"], "")

    def test_matching_revision_is_not_drift(self) -> None:
        env = {**parse_env_example(), "L9_STUB_REVISION": stub_revision_expected()}
        self.assertFalse(run(env)["stub_drift"])

    def test_stub_writes_its_revision_into_the_session_env(self) -> None:
        # Since revision 2026-11-20.4 the stub exports its revision and the durable
        # env is written by the steps it hands to web/setup.sh.
        stub = "\n".join(
            (ADAPTER / "web" / name).read_text(encoding="utf-8")
            for name in ("setup.bootstrap.sh", "setup.bootstrap_steps.sh")
        )
        self.assertIn(
            "export L9_STUB_REVISION", (ADAPTER / "web" / "setup.bootstrap.sh").read_text()
        )
        self.assertIn("export L9_STUB_REVISION=", stub)
        self.assertIn("unset GRAPHITI_MCP_URL GRAPHITI_MCP_TOKEN", stub)
        self.assertIn("bind_l9_memory_interpreter", stub)
        self.assertIn("export L9_MEMORY_INTERPRETER=", stub)


class AccountFieldsDocumentTests(unittest.TestCase):
    """T-33: paste-ready text plus a checksum to confirm the paste landed."""

    def test_document_carries_every_expected_key_and_a_checksum(self) -> None:
        expected = parse_env_example()
        body = account_fields_markdown(expected, "test-rev")
        for key in expected:
            self.assertIn(f"{key}=", body)
        self.assertIn("Checksum", body)
        self.assertIn("test-rev", body)

    def test_generated_document_is_committed(self) -> None:
        self.assertTrue((REPO / "docs" / "ACCOUNT_FIELDS.md").is_file())

    def test_committed_documents_match_the_generator(self) -> None:
        """The paste-ready docs are regenerated, never hand-maintained (audit RA-07).

        They once still listed variables the example had retired, so the field a
        human pastes from carried L9_MEMORY_AGENT_ID, USER_ID and L9_MEMORY_SOURCE.
        Regenerate with ``verify_account_env.py --emit-fields``.
        """
        expected = parse_env_example()
        revision = stub_revision_expected()
        for path, text in (
            (REPO / "docs" / "ACCOUNT_FIELDS.md", account_fields_markdown(expected, revision)),
            (
                REPO / "docs" / "account-fields" / "ENVIRONMENT_VARIABLES.md",
                variables_field_markdown(expected),
            ),
            (
                REPO / "docs" / "account-fields" / "SETUP_SCRIPT.md",
                setup_script_markdown(revision),
            ),
        ):
            # The per-field docs are optional (#1608 removed them; operator P0
            # MAIN-RED directive 2026-12-09). Present, they must still match.
            if path.parent.name == "account-fields" and not path.is_file():
                continue
            self.assertEqual(
                text, path.read_text(encoding="utf-8"), f"{path.name} is stale: run --emit-fields"
            )


class NetworkPostureTests(unittest.TestCase):
    """T-34: the contradiction is resolved by a recorded decision plus a probe."""

    def test_decision_document_exists_and_picks_a_posture(self) -> None:
        body = (REPO / "docs" / "NETWORK_POSTURE.md").read_text(encoding="utf-8")
        self.assertIn("least privilege", body.lower())
        self.assertIn("app.infisical.com", body)
        self.assertIn("sonarcloud.io", body)

    def test_probe_asserts_the_chosen_posture(self) -> None:
        # Inject reachability rather than touching the network.
        original = probe_network_posture.reachable
        try:
            probe_network_posture.reachable = lambda host, timeout=0: (
                host
                in (
                    "app.infisical.com",
                    "sonarcloud.io",
                    "github.com",
                    "api.github.com",
                    "pypi.org",
                )
            )
            wide = probe_network_posture.run()
            self.assertFalse(wide["ok"])
            self.assertIn("app.infisical.com", wide["violations"])

            probe_network_posture.reachable = lambda host, timeout=0: (
                host in ("github.com", "api.github.com", "pypi.org")
            )
            tight = probe_network_posture.run()
            self.assertTrue(tight["ok"], tight)
            self.assertEqual(tight["violations"], [])
        finally:
            probe_network_posture.reachable = original


class PlatformBlockTests(unittest.TestCase):
    """Hosted Claude Code no longer probes the retired capability broker.

    Identity/reachability classification for the retired broker lives under
    ops/secrets/_archived/capability-broker/tests/. This adapter must not
    re-introduce that probe as a SessionStart or install health check.
    """

    def test_session_start_does_not_invoke_probe_broker(self) -> None:
        src = (ADAPTER / "hooks" / "session_start_claude_governance.sh").read_text(encoding="utf-8")
        self.assertNotIn("probe_broker.py", src)
        self.assertIn("capability_broker=retired", src)

    def test_install_does_not_probe_the_broker(self) -> None:
        src = (ADAPTER / "install.sh").read_text(encoding="utf-8")
        self.assertNotIn("probe_broker.py", src)
        self.assertIn("capability broker experiment retired", src)

    def test_bootstrap_does_not_export_or_probe_broker_url(self) -> None:
        src = (ADAPTER / "web" / "setup.bootstrap.sh").read_text(encoding="utf-8")
        self.assertNotIn("L9_CAPABILITY_BROKER_URL", src)


class DegradedModeContractTests(unittest.TestCase):
    """T-38: the still-valid operation set is written down, not inferred."""

    def setUp(self) -> None:
        self.body = (REPO / "docs" / "DEGRADED_MODE_CONTRACT.md").read_text(encoding="utf-8")

    def test_enumerates_what_still_works(self) -> None:
        for tool in ("git", "gh api", "uv", "pre-commit", "node"):
            self.assertIn(tool, self.body)

    def test_enumerates_what_does_not(self) -> None:
        for broken in ("sonar.read_issues", "context7.mcp", "gitguardian.mcp", "GraphQL"):
            self.assertIn(broken, self.body)

    def test_carries_the_anchor_the_client_points_at(self) -> None:
        from capability_client import PLATFORM_BLOCK_TRACKING

        anchor = PLATFORM_BLOCK_TRACKING.split("#", 1)[1]
        self.assertIn(f'id="{anchor}"', self.body)

    def test_refuses_the_paste_a_secret_escape_hatch(self) -> None:
        self.assertIn("never", self.body.lower())
        self.assertIn("SONAR_TOKEN", self.body)
        self.assertIn("INFISICAL_CLIENT_SECRET", self.body)


class PasteIntegrityTests(unittest.TestCase):
    """A fence-contaminated paste must fail loudly instead of executing prose.

    docs/account-fields/SETUP_SCRIPT.md renders the stub inside a fenced code
    block. Selecting the section rather than the fence body puts the fence lines
    into the Setup script field. A fence is three backticks: bash reads an empty
    command substitution plus one leftover backtick, which opens a substitution
    that runs to the closing fence.

    Measured 2026-08-22 with the pre-fix stub: the backticks in its own comments
    closed and reopened that substitution, pushing comment prose out of comment
    position so bash executed English as commands, ran git clone with an empty
    target directory, and exited 127 with the environment half-built.

    Two properties keep that from recurring, and both are asserted here rather
    than trusted: the stub carries no backticks, and it detects being swallowed
    into a substitution and refuses.
    """

    STUB = ADAPTER / "web" / "setup.bootstrap.sh"

    def setUp(self) -> None:
        self.body = self.STUB.read_text(encoding="utf-8")

    def test_stub_contains_no_backticks(self) -> None:
        """Every backtick here is markdown decoration and a live detonator."""
        offenders = [
            f"{n}: {line}" for n, line in enumerate(self.body.splitlines(), 1) if "`" in line
        ]
        self.assertEqual(
            [],
            offenders,
            "setup.bootstrap.sh must stay backtick-free; a stray backtick lets a "
            "pasted markdown fence execute the surrounding comment prose as shell:\n"
            + "\n".join(offenders),
        )

    def test_stub_never_prints_a_credential_value(self) -> None:
        """A status line names a credential; it never expands one.

        ``${KEY:+proxied}${KEY:-none}`` printed ``proxied<key>`` whenever the key
        was set (audit RA-01). Output commands may mention a credential's name
        and may test it for emptiness, but must not substitute its value.
        """
        credential = re.compile(
            r"\$\{?!?[A-Z0-9_]*(?:KEY|SECRET|TOKEN|PASSWORD|CLIENT_ID)[A-Z0-9_]*"
        )
        output = re.compile(r"^\s*(?:note|warn|echo|printf)\b")
        offenders = [
            f"{n}: {line}"
            for n, line in enumerate(self.body.splitlines(), 1)
            if output.match(line) and credential.search(line)
        ]
        self.assertEqual([], offenders, "\n".join(offenders))

    def test_stub_describes_the_current_secrets_plane(self) -> None:
        """Comments match the 2026-09-24 secrets law and the Context7 vault bridge."""
        # The secrets-plane scrub moved into the hand-off steps at revision 2026-11-20.4.
        body = self.body + (ADAPTER / "web" / "setup.bootstrap_steps.sh").read_text(
            encoding="utf-8"
        )
        for stale in ("behind the broker", "references it as ${VAR}", "Infisical UA into"):
            self.assertNotIn(stale, body)
        self.assertIn("run_vault_mcp_bridge.sh context7", body)
        self.assertIn("L9_INFISICAL_CLIENT_SECRET", body)

    def test_stub_carries_both_paste_markers(self) -> None:
        """The docs tell a human to select between these; they must exist."""
        self.assertIn("L9-PASTE-BEGIN", self.body)
        self.assertIn("L9-PASTE-END", self.body)

    def test_stub_is_syntactically_valid(self) -> None:
        proc = subprocess.run(["bash", "-n", str(self.STUB)], capture_output=True, text=True)
        self.assertEqual(0, proc.returncode, proc.stderr)

    def _run(self, script: str, env_extra: dict[str, str]) -> subprocess.CompletedProcess:
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "init-script.sh"
            path.write_text(script, encoding="utf-8")
            home = Path(tmp) / "home"
            home.mkdir()
            env = {
                "PATH": os.environ.get("PATH", "/usr/bin:/bin"),
                "HOME": str(home),
                # Deliberately unreachable: this test is about paste integrity,
                # not about cloning, and it must not touch the network.
                "L9_GOVERNANCE_REMOTE": str(Path(tmp) / "no-such-repo.git"),
                **env_extra,
            }
            return subprocess.run(
                ["bash", str(path)],
                capture_output=True,
                text=True,
                env=env,
                stdin=subprocess.DEVNULL,
                timeout=120,
            )

    def test_fence_contaminated_paste_is_refused_by_name(self) -> None:
        """The exact bad paste: heading, fences, stub, and trailing prose."""
        fence = "`" * 3
        contaminated = "\n".join(
            [
                "## Paste this",
                "",
                fence + "bash",
                self.body.rstrip(),
                fence,
                "",
                "## Verify the paste took",
                "",
                "Start a NEW session, then:",
                "",
            ]
        )
        proc = self._run(contaminated, {"CLAUDE_CODE_REMOTE": "true"})

        self.assertIn("L9 bootstrap FATAL", proc.stderr)
        self.assertIn("markdown fence", proc.stderr)
        # The pre-fix signature: comment prose reaching the shell as commands.
        # These words appear only inside comments, so seeing them reported as
        # commands means the comment structure was destroyed again.
        for prose in ("arrives:", "succeeds:", "unreliable"):
            self.assertNotIn(
                f"{prose} command not found",
                proc.stderr,
                "comment prose is being executed as shell again",
            )
        # And the guard must stop the run before it reaches the clone.
        self.assertNotIn("governance clone FAILED", proc.stderr)

    def test_clean_paste_is_not_flagged(self) -> None:
        """The guard must not fire on the paste the documentation asks for."""
        proc = self._run(self.body, {"CLAUDE_CODE_REMOTE": "true"})
        self.assertNotIn("L9 bootstrap FATAL", proc.stderr)
        # Proof it ran past the guard and down the real path.
        self.assertIn("governance clone FAILED", proc.stderr)

    def test_clean_paste_on_local_cli_exits_zero(self) -> None:
        """Not a cloud session: the stub is a no-op, guard included."""
        proc = self._run(self.body, {})
        self.assertEqual(0, proc.returncode, proc.stderr)
        self.assertNotIn("L9 bootstrap FATAL", proc.stderr)


if __name__ == "__main__":
    unittest.main()
