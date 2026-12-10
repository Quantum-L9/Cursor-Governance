"""Program Execution's connection to the Autonomy Surface Profile.

The pipeline runs only at the stage the profile names, only on the operator's
explicit statement, inside the profile's lanes, and bound to the admitted
coding-agent execution projection. Each of those is a refusal here before it
is anything else.
"""

from __future__ import annotations

import importlib.util
import json
import os
import sys
import unittest
import unittest.mock
from pathlib import Path

import yaml

PE_ROOT = Path(__file__).resolve().parents[2]
GOV_ROOT = PE_ROOT.parents[1]
sys.path.insert(0, str(Path(__file__).resolve().parent))

from test_run_campaign import (  # type: ignore[import-not-found]  # noqa: E402
    OPERATOR_INVOCATION_ENV,
    SCRIPT,
    _load,
)


def _module():
    spec = importlib.util.spec_from_file_location(
        "campaign_authority_under_test", PE_ROOT / "scripts/campaign_authority.py"
    )
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


authority = _module()
LIVE = authority.load_campaign_authority(GOV_ROOT)


def _profile(tmp: Path, block: object) -> Path:
    path = tmp / authority.SURFACE_PROFILE
    path.parent.mkdir(parents=True, exist_ok=True)
    document = {"authority_order": ["CANONICAL_LAW"]}
    if block is not None:
        document["campaign_execution"] = block
    path.write_text(yaml.safe_dump(document), encoding="utf-8")
    return tmp


class ProfileBlockTests(unittest.TestCase):
    def test_the_live_profile_connects_program_execution_at_the_manual_stage(self) -> None:
        self.assertEqual(LIVE["stage"], "registered")
        # CL16 (operator decision 2026-12-08): no gate on who invokes.
        self.assertEqual(LIVE["invocation"], "unrestricted")
        self.assertEqual(LIVE["ambient_routing"], "not_configured")
        self.assertNotIn("invocation_evidence_env", LIVE)
        self.assertEqual(LIVE["invocation_record"], "runtime/INVOCATION.json")
        self.assertEqual(LIVE["make_target"], "campaign")
        self.assertEqual(LIVE["autonomy"]["provider"], "root-autonomy-control-plane")
        self.assertIs(LIVE["autonomy"]["owns_program_state"], False)
        self.assertEqual(
            LIVE["projection_binding"]["profile_ref"], "l9.projection/coding-agent-execution@1"
        )
        for relative in (
            LIVE["runner"],
            LIVE["autonomy"]["effect_enforcement"],
            LIVE["autonomy"]["concurrency_policy"],
            LIVE["projection_binding"]["binding"],
        ):
            self.assertTrue((GOV_ROOT / relative).is_file(), relative)

    def test_the_pipeline_binds_what_the_coding_agent_mode_selects(self) -> None:
        """One selection, two consumers: a session (/coding-agent) and a campaign."""
        declared = LIVE["projection_binding"]
        mode = yaml.safe_load((GOV_ROOT / declared["mode_contract"]).read_text("utf-8"))
        selected = {item["ref"]: item for item in mode["selection"]["projections"]}
        self.assertIn(declared["profile_ref"], selected)
        self.assertEqual(selected[declared["profile_ref"]]["binding"], declared["binding"])
        self.assertIs(selected[declared["profile_ref"]]["required"], True)

    def test_the_session_start_block_does_not_advertise_program_execution(self) -> None:
        """Connected is not ambient: no session is told the pipeline exists."""
        profile = yaml.safe_load((GOV_ROOT / authority.SURFACE_PROFILE).read_text("utf-8"))
        for key in ("session_start_block", "llm_rules_override"):
            self.assertNotIn("program-execution", profile[key])
            self.assertNotIn("run_campaign", profile[key])

    def test_the_root_make_graph_registers_only_the_campaign_targets(self) -> None:
        for name in ("Makefile", "Repo.mk"):
            self.assertNotIn(
                "ops/make/program-execution.mk", (GOV_ROOT / name).read_text("utf-8"), name
            )
        self.assertIn("\ninclude ops/make/campaign.mk\n", (GOV_ROOT / "Repo.mk").read_text("utf-8"))
        fragment = (GOV_ROOT / "ops/make/campaign.mk").read_text("utf-8")
        self.assertIn("L9_TARGETS += \\\n\tcampaign \\\n\tcampaign-check-input\n", fragment)
        # The registered target finishes at `pr` and reads the mode where it was invoked.
        self.assertIn('--until "$(or $(CAMPAIGN_UNTIL),pr)"', fragment)
        self.assertIn('L9_PE_MODE_WORKSPACE="$(WS)"', fragment)

    def _refused(self, block: object, code: str) -> None:
        import tempfile

        with tempfile.TemporaryDirectory() as raw:
            root = _profile(Path(raw), block)
            with self.assertRaises(authority.CampaignAuthorityError) as caught:
                authority.load_campaign_authority(root)
        self.assertEqual(caught.exception.code, code)

    def test_an_absent_block_is_retirement(self) -> None:
        self._refused(None, "CAMPAIGN_AUTHORITY_ABSENT")

    def test_an_unknown_stage_executes_nothing(self) -> None:
        for stage in ("retired", "", "autonomous", "Registered"):
            self._refused({**LIVE, "stage": stage}, "CAMPAIGN_STAGE_NOT_EXECUTABLE")

    def test_a_block_that_widens_publication_authority_is_refused(self) -> None:
        for action in ("push", "pull_request", "merge"):
            self._refused({**LIVE, action: "allowed"}, "CAMPAIGN_AUTHORITY_WIDENED")
        # Merge is never a campaign act, even through the make pr route.
        self._refused({**LIVE, "merge": "via_make_pr_only"}, "CAMPAIGN_AUTHORITY_WIDENED")
        # The only publication route is the governance SSOT make pr.
        publication = LIVE["publication"]
        self._refused({**LIVE, "publication": None}, "CAMPAIGN_AUTHORITY_WIDENED")
        self._refused(
            {**LIVE, "publication": {**publication, "route": "raw_push"}},
            "CAMPAIGN_AUTHORITY_WIDENED",
        )
        for raw in ("raw_push", "raw_pull_request"):
            self._refused(
                {**LIVE, "publication": {**publication, raw: "allowed"}},
                "CAMPAIGN_AUTHORITY_WIDENED",
            )

    def test_the_live_block_publishes_only_through_the_ssot_make_pr(self) -> None:
        self.assertEqual(LIVE["push"], "via_make_pr_only")
        self.assertEqual(LIVE["pull_request"], "via_make_pr_only")
        self.assertEqual(LIVE["merge"], "forbidden")
        self.assertEqual(LIVE["completion_boundary"], "pr")
        self.assertEqual(LIVE["publication"]["route"], "make_pr_ssot")
        self.assertEqual(LIVE["publication"]["remediate"], "0")

    def test_a_block_naming_another_autonomy_provider_is_refused(self) -> None:
        self._refused(
            {**LIVE, "autonomy": {**LIVE["autonomy"], "provider": "someone-else"}},
            "CAMPAIGN_AUTONOMY_PROVIDER_INVALID",
        )
        self._refused(
            {**LIVE, "autonomy": {**LIVE["autonomy"], "owns_program_state": True}},
            "CAMPAIGN_AUTONOMY_PROVIDER_INVALID",
        )


def _role(home: Path, session: str, role: str, master: str = "session_master") -> None:
    roles = home / ".l9" / "cto" / "roles"
    roles.mkdir(parents=True, exist_ok=True)
    (roles / f"{session}.json").write_text(
        json.dumps(
            {
                "schema": "l9.session-role/v1",
                "role": role,
                "session_id": session,
                "cto_session": master,
            }
        ),
        encoding="utf-8",
    )


class InvocationRecordTests(unittest.TestCase):
    """CL16: the invocation record is an audit record, never a gate."""

    def test_no_evidence_is_recorded_as_unknown_never_refused(self) -> None:
        import tempfile

        with tempfile.TemporaryDirectory() as raw:
            record = authority.invocation_record(LIVE, {}, home=Path(raw))
        self.assertEqual(record["invocation"], "unrestricted")
        self.assertEqual(record["invoker"]["session_id"], "unknown")
        self.assertEqual(record["invoker"]["role"], "unknown")
        self.assertEqual(record["instruction"], "unknown")
        self.assertEqual(record["campaign_id"], "unknown")

    def test_no_identity_is_refused(self) -> None:
        """A builder, a CTO, CTO-PEC, a child, an auditor and an unregistered session."""
        import tempfile

        with tempfile.TemporaryDirectory() as raw:
            home = Path(raw)
            _role(home, "s-cto", "cto")
            _role(home, "s-cto-pec", "cto", master="s-master")
            _role(home, "s-child", "swarm_child")
            _role(home, "s-auditor", "auditor")
            seen = {}
            for session in ("s-builder", "s-cto", "s-cto-pec", "s-child", "s-auditor", "s-none"):
                record = authority.invocation_record(
                    LIVE, {"CLAUDE_CODE_SESSION_ID": session}, campaign_id="C1", home=home
                )
                seen[session] = record["invoker"]["role"]
                self.assertEqual(record["invoker"]["session_id"], session)
                self.assertEqual(record["campaign_id"], "C1")
        self.assertEqual(
            seen,
            {
                "s-builder": "unknown",
                "s-cto": "cto",
                "s-cto-pec": "cto",
                "s-child": "swarm_child",
                "s-auditor": "auditor",
                "s-none": "unknown",
            },
        )

    def test_the_role_comes_from_the_account_home_never_an_env_override(self) -> None:
        import tempfile

        with tempfile.TemporaryDirectory() as raw:
            home, forged = Path(raw) / "home", Path(raw) / "forged"
            _role(forged, "s1", "cto")
            env = {
                "CLAUDE_CODE_SESSION_ID": "s1",
                "L9_SESSION_ROLE_DIR": str(forged / ".l9" / "cto" / "roles"),
            }
            record = authority.invocation_record(LIVE, env, home=home)
        self.assertEqual(record["invoker"]["role"], "unknown")

    def test_a_requesting_instruction_is_recorded_verbatim(self) -> None:
        import tempfile

        statement = "run the pec-live-proof-v1 campaign through Program Execution"
        with tempfile.TemporaryDirectory() as raw:
            for name in ("L9_PE_INVOCATION_INSTRUCTION", OPERATOR_INVOCATION_ENV):
                record = authority.invocation_record(
                    LIVE,
                    {name: statement, "L9_GOVERNANCE_SURFACE": "claude-code"},
                    home=Path(raw),
                )
                self.assertEqual(record["instruction"], statement)
                self.assertTrue(record["instruction_digest"].startswith("sha256:"))
                self.assertEqual(record["governance_surface"], "claude-code")

    def test_each_run_appends_and_none_is_rewritten(self) -> None:
        import tempfile

        with tempfile.TemporaryDirectory() as raw:
            workspace = Path(raw)
            first = authority.invocation_record(
                LIVE, {"L9_PE_INVOCATION_INSTRUCTION": "start the demo campaign"}, home=workspace
            )
            second = authority.invocation_record(LIVE, {}, home=workspace)
            authority.record_invocation(workspace, first)
            path = authority.record_invocation(workspace, second)
            log = json.loads(path.read_text("utf-8"))["invocations"]
        self.assertEqual(
            [item["instruction"] for item in log], ["start the demo campaign", "unknown"]
        )

    def test_the_runner_does_not_refuse_for_who_called(self) -> None:
        """The public entry with no instruction and no mode: no identity refusal."""
        import tempfile

        runner = _load("run_campaign_authority_guard", SCRIPT)
        with tempfile.TemporaryDirectory() as raw:
            tmp = Path(raw)
            env = {k: v for k, v in os.environ.items() if k != OPERATOR_INVOCATION_ENV}
            with unittest.mock.patch.dict("os.environ", env, clear=True):
                with self.assertRaises(Exception) as caught:
                    runner.run_campaign(
                        tmp / "does-not-exist.yaml",
                        until="execute",
                        primary=tmp / "primary",
                        repo_root=tmp / "host",
                        l9_root=tmp / "l9",
                    )
        # It gets past who-called and stops on the missing input, as any caller would.
        self.assertIn("PE_CAMPAIGN_INPUT_REJECTED", str(caught.exception))
        self.assertNotIn("OPERATOR_INVOCATION", str(caught.exception))
        self.assertNotIn("CODING_AGENT_MODE", str(caught.exception))

    def test_no_code_path_gates_on_the_legacy_invocation_variable(self) -> None:
        roots = [GOV_ROOT / "environment/program-execution", GOV_ROOT / "ops/make"]
        offenders = []
        for root in roots:
            for path in root.rglob("*"):
                if "tests" in path.parts or path.suffix not in {".py", ".mk", ".sh", ".yaml"}:
                    continue
                text = path.read_text("utf-8", errors="replace")
                for code in ("OPERATOR_INVOCATION_REQUIRED", "OPERATOR_INVOCATION_NOT_A_STATEMENT"):
                    if code in text:
                        offenders.append(f"{path.relative_to(GOV_ROOT)}: {code}")
        self.assertEqual(offenders, [])


class LaneCeilingTests(unittest.TestCase):
    def test_the_ceiling_is_the_autonomy_profiles(self) -> None:
        ceiling = authority.lane_ceiling(GOV_ROOT, {"L9_GOVERNANCE_SURFACE": "claude-code"})
        policy = json.loads(
            (GOV_ROOT / "ops/autonomy/claude-execution-profiles.json").read_text("utf-8")
        )
        granted = policy["profiles"][ceiling["profile"]]
        self.assertEqual(ceiling["total_lanes"], granted["max_parallel"])
        self.assertEqual(ceiling["mutation_lanes"], granted["max_mutation_lanes"])

    def test_resolving_the_ceiling_leaves_sys_path_as_it_found_it(self) -> None:
        before = list(sys.path)
        authority.lane_ceiling(GOV_ROOT, {})
        self.assertEqual(sys.path, before)

    def test_program_execution_may_narrow_the_lanes(self) -> None:
        ceiling = {"profile": "p", "total_lanes": 8, "mutation_lanes": 4}
        self.assertEqual(authority.narrowed_lanes(ceiling, total_lanes=4, mutation_lanes=2), (4, 2))
        self.assertEqual(authority.narrowed_lanes(ceiling, total_lanes=8, mutation_lanes=4), (8, 4))

    def test_program_execution_may_not_exceed_them(self) -> None:
        ceiling = {"profile": "p", "total_lanes": 8, "mutation_lanes": 4}
        for total, mutation in ((9, 1), (1, 5)):
            with self.assertRaises(authority.CampaignAuthorityError) as caught:
                authority.narrowed_lanes(ceiling, total_lanes=total, mutation_lanes=mutation)
            self.assertEqual(caught.exception.code, "LANE_POLICY_EXCEEDS_AUTONOMY_PROFILE")

    def test_the_live_concurrency_policy_fits_the_live_profile(self) -> None:
        runner = _load("run_campaign_authority_lanes", SCRIPT)
        budget = runner._peer_concurrency_budget()
        ceiling = authority.lane_ceiling(GOV_ROOT)
        self.assertLessEqual(budget.total_lanes, ceiling["total_lanes"])
        self.assertLessEqual(budget.mutation_lanes, ceiling["mutation_lanes"])


def _reader(tmp: Path, report: object) -> Path:
    """A governance root whose status reader prints `report`."""
    root = tmp / "gov"
    binding = yaml.safe_load((GOV_ROOT / LIVE["projection_binding"]["binding"]).read_text("utf-8"))
    target = root / LIVE["projection_binding"]["binding"]
    target.parent.mkdir(parents=True)
    target.write_text(yaml.safe_dump(binding), encoding="utf-8")
    reader = root / binding["verification"]["status_reader"]
    reader.parent.mkdir(parents=True)
    reader.write_text(f"print({json.dumps(json.dumps(report))})\n", encoding="utf-8")
    bundle = root / binding["bundle"]["path"]
    (bundle / "projections").mkdir(parents=True)
    (bundle / binding["bundle"]["lock"]).write_text("{}\n", encoding="utf-8")
    (bundle / "projections" / "invariants.projection.json").write_text("{}\n", encoding="utf-8")
    return root


class ProjectionBindingTests(unittest.TestCase):
    def _bind(self, report: object):
        import tempfile

        with tempfile.TemporaryDirectory() as raw:
            return authority.bind_coding_projection(_reader(Path(raw), report), LIVE)

    def test_a_verified_admitted_bundle_binds(self) -> None:
        for status in ("CURRENT", "BOUND"):
            record = self._bind(
                {
                    "status": status,
                    "admission": {"status": "ADMITTED_AND_CURRENT"},
                    "bundle_revision": "a" * 40,
                    "components": ["invariants"],
                }
            )
            self.assertEqual(record["status"], status)
            self.assertEqual(record["profile_ref"], "l9.projection/coding-agent-execution@1")
            self.assertEqual(
                [view["path"].rsplit("/", 1)[-1] for view in record["views"]],
                ["invariants.projection.json"],
            )

    def test_anything_short_of_bound_binds_nothing(self) -> None:
        for status in ("STALE", "UNVERIFIED", "BLOCKED", "REJECTED"):
            with self.assertRaises(authority.CampaignAuthorityError) as caught:
                self._bind({"status": status, "admission": {"status": "ADMITTED_AND_CURRENT"}})
            self.assertEqual(caught.exception.code, "PROJECTION_NOT_BOUND", status)

    def test_a_bound_bundle_without_proved_admission_binds_nothing(self) -> None:
        with self.assertRaises(authority.CampaignAuthorityError) as caught:
            self._bind({"status": "CURRENT", "admission": {"status": "UNRESOLVED"}})
        self.assertEqual(caught.exception.code, "PROJECTION_ADMISSION_NOT_PROVED")

    def test_an_unreadable_verifier_binds_nothing(self) -> None:
        with self.assertRaises(authority.CampaignAuthorityError) as caught:
            self._bind("not a report")
        self.assertEqual(caught.exception.code, "PROJECTION_VERIFIER_UNREADABLE")

    def test_a_campaign_is_not_resumed_across_a_rebind(self) -> None:
        import tempfile

        with tempfile.TemporaryDirectory() as raw:
            workspace = Path(raw)
            first = {"bundle_lock_digest": "sha256:1", "bundle_revision": "one"}
            authority.record_projection_binding(workspace, first)
            path = authority.record_projection_binding(workspace, dict(first))
            record = json.loads(path.read_text("utf-8"))
            self.assertEqual(record["bootstrap"], first)
            self.assertEqual(len(record["verified"]), 1)
            with self.assertRaises(authority.CampaignAuthorityError) as caught:
                authority.record_projection_binding(
                    workspace, {"bundle_lock_digest": "sha256:2", "bundle_revision": "two"}
                )
            self.assertEqual(caught.exception.code, "PROJECTION_BINDING_DRIFT")

    def test_the_live_runner_has_no_environment_skip(self) -> None:
        source = SCRIPT.read_text("utf-8")
        start = source.index("def default_bind_projection(")
        body = source[start : source.index("\ndef ", start + 1)]
        self.assertNotIn("os.environ", body)


BUNDLE = GOV_ROOT / "generated/governance/coding_agent_execution"


def _active(views: list[Path] | None = None) -> dict:
    return {
        "mode": "ACTIVE",
        "requested_at": "2026-11-13T00:00:00Z",
        "load": [
            {
                "ref": "l9.projection/coding-agent-execution@1",
                "views": [
                    str(view) for view in views or sorted((BUNDLE / "projections").glob("*.json"))
                ],
            }
        ],
    }


def _ours() -> dict:
    lock = json.loads((BUNDLE / "bundle.lock.json").read_text("utf-8"))
    return {
        "bundle_revision": lock["authority"]["revision"],
        "views": [
            {"path": str(view.relative_to(GOV_ROOT)), "digest": authority._digest_file(view)}
            for view in sorted((BUNDLE / "projections").glob("*.json"))
        ],
    }


class CodingAgentModeTests(unittest.TestCase):
    """The operator's /coding-agent switch gates the pipeline's projection binding."""

    def _mode(self, report: dict, environ: dict | None = None) -> tuple[dict, list]:
        seen: list = []

        def status(runner: str, ssot: Path, workspace: Path) -> dict:
            seen.append((runner, ssot, workspace))
            return report

        return authority.coding_agent_mode(LIVE, environ=environ or {}, status=status), seen

    def test_the_live_profile_requires_the_coding_agent_mode(self) -> None:
        binding = LIVE["projection_binding"]
        self.assertEqual(binding["required_mode"], "coding-agent")
        self.assertEqual(binding["mode_runner"], "ops/autonomy/coding_agent_mode.py")
        self.assertTrue((GOV_ROOT / binding["mode_runner"]).is_file())

    def test_a_block_that_drops_the_mode_requirement_is_refused(self) -> None:
        import tempfile

        for projection in (
            {**LIVE["projection_binding"], "required_mode": None},
            {**LIVE["projection_binding"], "required_mode": "architect"},
            {**LIVE["projection_binding"], "mode_runner": ""},
        ):
            with tempfile.TemporaryDirectory() as raw:
                root = _profile(Path(raw), {**LIVE, "projection_binding": projection})
                with self.assertRaises(authority.CampaignAuthorityError) as caught:
                    authority.load_campaign_authority(root)
                self.assertEqual(caught.exception.code, "PROJECTION_MODE_UNDECLARED")

    def test_anything_but_active_executes_nothing(self) -> None:
        for report in (
            {"mode": "OFF", "reason": "NOT_REQUESTED_IN_THIS_WORKSPACE"},
            {"mode": "OFF", "reason": "REQUESTED_IN_ANOTHER_SESSION"},
            {"mode": "STALE", "reason": "MODE_CONTRACT_CHANGED_SINCE_REQUEST"},
            {"mode": "REJECTED", "reason": "STATE_UNREADABLE"},
            {"mode": "BLOCKED", "blockers": [{"ref": "x", "reason": "ADMISSION_NOT_PROVED"}]},
        ):
            with self.assertRaises(authority.CampaignAuthorityError) as caught:
                self._mode(report)
            self.assertEqual(caught.exception.code, "CODING_AGENT_MODE_OFF", report)
            self.assertIn(report["mode"], str(caught.exception))

    def test_the_mode_is_read_in_the_invoking_workspace_from_the_ssot(self) -> None:
        import tempfile

        with tempfile.TemporaryDirectory() as raw:
            record, seen = self._mode(
                _active(), {"L9_PE_MODE_WORKSPACE": raw, "L9_GOVERNANCE_DIR": str(GOV_ROOT)}
            )
        self.assertEqual(
            seen, [("ops/autonomy/coding_agent_mode.py", GOV_ROOT.resolve(), Path(raw).resolve())]
        )
        self.assertEqual(record["mode"], "ACTIVE")
        self.assertEqual(record["bundle_revision"], _ours()["bundle_revision"])

    def test_an_active_mode_with_the_same_revision_and_views_binds(self) -> None:
        mode, _ = self._mode(_active())
        bound = authority.bind_with_mode(_ours(), mode)
        self.assertEqual(bound["coding_agent_mode"]["bundle_revision"], _ours()["bundle_revision"])

    def test_a_mode_on_another_revision_is_refused(self) -> None:
        mode, _ = self._mode(_active())
        with self.assertRaises(authority.CampaignAuthorityError) as caught:
            authority.bind_with_mode({**_ours(), "bundle_revision": "b" * 40}, mode)
        self.assertEqual(caught.exception.code, "CODING_AGENT_MODE_MISMATCH")

    def test_a_mode_loading_different_views_is_refused(self) -> None:
        mode, _ = self._mode(_active())
        ours = _ours()
        ours["views"][0] = {**ours["views"][0], "digest": "sha256:" + "0" * 64}
        with self.assertRaises(authority.CampaignAuthorityError) as caught:
            authority.bind_with_mode(ours, mode)
        self.assertEqual(caught.exception.code, "CODING_AGENT_MODE_MISMATCH")

    def test_the_real_mode_command_reports_off_without_a_request(self) -> None:
        """No stub: the SSOT's own /coding-agent status, in a workspace that never asked."""
        import tempfile

        with tempfile.TemporaryDirectory() as raw:
            with self.assertRaises(authority.CampaignAuthorityError) as caught:
                authority.coding_agent_mode(
                    LIVE,
                    environ={"L9_PE_MODE_WORKSPACE": raw, "L9_GOVERNANCE_DIR": str(GOV_ROOT)},
                )
        self.assertEqual(caught.exception.code, "CODING_AGENT_MODE_OFF")
        self.assertIn("NOT_REQUESTED_IN_THIS_WORKSPACE", str(caught.exception))

    def test_the_live_bind_binds_the_run_not_the_invoker(self) -> None:
        """CL16: the run binds the projection itself; the invoker's mode is not read."""
        source = SCRIPT.read_text("utf-8")
        start = source.index("def default_bind_projection(")
        body = source[start : source.index("\ndef ", start + 1)]
        self.assertIn("bind_coding_projection(", body)
        self.assertNotIn("coding_agent_mode(", body)
        self.assertNotIn("require_coding_agent_mode", source)


if __name__ == "__main__":
    unittest.main()
