"""Host-native Task admission: remediator / recon / issue without PEC.

Program Execution stay fail-closed when a token is presented. These tests
cover the path that must not require a campaign, lease, or runtime.sqlite3.
"""

from __future__ import annotations

import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

_GOV_ROOT = Path(__file__).resolve().parents[4]
if str(_GOV_ROOT) not in sys.path:
    sys.path.insert(0, str(_GOV_ROOT))

from environment.agents.lifecycle import compose_start, compose_stop, receipts  # noqa: E402


class HostNativeLifecycleTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        os.environ["L9_RUNTIME_ROOT"] = self.tmp.name
        self.addCleanup(os.environ.pop, "L9_RUNTIME_ROOT", None)
        os.environ.pop("L9_AUTONOMY_RUNTIME_DB", None)

    @staticmethod
    def _pre(tool_use_id: str, subagent_type: str | None) -> dict:
        tool_input: dict = {"description": "host-native child", "prompt": "no PE token"}
        if subagent_type is not None:
            tool_input["subagent_type"] = subagent_type
        return {
            "hook_event_name": "preToolUse",
            "tool_name": "Task",
            "tool_use_id": tool_use_id,
            "tool_input": tool_input,
        }

    @staticmethod
    def _start(tool_call_id: str, subagent_id: str) -> dict:
        return {
            "hook_event_name": "subagentStart",
            "subagent_id": subagent_id,
            "tool_call_id": tool_call_id,
            "parent_conversation_id": "conv-native",
            "model": "cursor-default",
            "is_parallel_worker": True,
        }

    def test_remediator_without_pe_is_allowed(self) -> None:
        pre = compose_start.compose_host_pre_tool_use(self._pre("tu-rem", "l9-pr-remediation"))
        self.assertEqual(pre["permission"], "allow", pre)
        self.assertEqual(pre["path"], "host-native")
        self.assertTrue(str(pre["lease_id"]).startswith("no-root-lease-"))
        start = compose_start.compose_host_subagent_start(self._start("tu-rem", "sub-rem"))
        self.assertEqual(start["permission"], "allow", start)
        correlation = receipts.load_host_correlation("sub-rem")
        self.assertIsNotNone(correlation)
        self.assertNotIn("runtime_database", correlation)
        self.assertEqual(correlation["tool_call_id"], "tu-rem")

    def test_recon_and_issue_types_are_allowed(self) -> None:
        for tool_use_id, subagent_type in (
            ("tu-recon", "l9-recon"),
            ("tu-watch", "l9-watch"),
            ("tu-issue", "l9-issue-remediation"),
            ("tu-gp", "generalPurpose"),
            ("tu-explore", "explore"),
        ):
            out = compose_start.compose_host_pre_tool_use(self._pre(tool_use_id, subagent_type))
            self.assertEqual(out["permission"], "allow", (subagent_type, out))

    def test_cursor_319_newline_ids_are_admitted(self) -> None:
        raw = "call-2f32f253-f91c-42f9-8ddb-ce97bd9a26dc-147\nfc_ozkJdPs-6SkKZu-7668baee-aws_ue1_0"
        pre = compose_start.compose_host_pre_tool_use(self._pre(raw, "explore"))
        self.assertEqual(pre["permission"], "allow", pre)
        start = compose_start.compose_host_subagent_start(self._start(raw, raw))
        self.assertEqual(start["permission"], "allow", start)

    def test_no_token_and_no_type_stays_denied(self) -> None:
        out = compose_start.compose_host_pre_tool_use(self._pre("tu-bare", None))
        self.assertEqual(out["permission"], "deny")
        self.assertIn("admission token", out["reason"])

    def test_token_without_runtime_database_stays_denied(self) -> None:
        payload = self._pre("tu-pe", "l9-pr-remediation")
        payload["tool_input"]["prompt"] = "L9_ADMISSION_TOKEN=admission-doesnotexist"
        out = compose_start.compose_host_pre_tool_use(payload)
        self.assertEqual(out["permission"], "deny")
        self.assertIn("runtime database", out["reason"])

    def test_leftover_pe_db_does_not_block_host_native(self) -> None:
        leftover = Path(self.tmp.name) / "leftover.sqlite3"
        leftover.write_bytes(b"")
        os.environ["L9_AUTONOMY_RUNTIME_DB"] = str(leftover)
        self.addCleanup(os.environ.pop, "L9_AUTONOMY_RUNTIME_DB", None)
        out = compose_start.compose_host_pre_tool_use(self._pre("tu-left", "l9-recon"))
        self.assertEqual(out["permission"], "allow", out)
        self.assertEqual(out["path"], "host-native")

    def test_uncorrelated_start_without_admission_stays_denied(self) -> None:
        out = compose_start.compose_host_subagent_start(self._start("tu-none", "sub-none"))
        self.assertEqual(out["permission"], "deny")

    def test_workspace_roots_stamps_head_sha(self) -> None:
        pre_payload = self._pre("tu-roots", "explore")
        pre_payload["workspace_roots"] = [str(_GOV_ROOT)]
        pre = compose_start.compose_host_pre_tool_use(pre_payload)
        self.assertEqual(pre["permission"], "allow", pre)
        start_payload = self._start("tu-roots", "sub-roots")
        start_payload["workspace_roots"] = [str(_GOV_ROOT)]
        start = compose_start.compose_host_subagent_start(start_payload)
        self.assertEqual(start["permission"], "allow", start)
        dispatch = receipts.load_dispatch(str(pre["action_id"]))
        self.assertIsNotNone(dispatch)
        self.assertEqual(dispatch.get("workspace"), str(_GOV_ROOT))
        self.assertRegex(str(dispatch.get("base_sha") or ""), r"^[0-9a-fA-F]{40}$")
        admission = receipts.load_host_admission("tu-roots")
        self.assertIsNotNone(admission)
        self.assertEqual(admission.get("workspace"), str(_GOV_ROOT))
        self.assertRegex(str(admission.get("base_sha") or ""), r"^[0-9a-fA-F]{40}$")

    def test_explore_prose_stop_harvests_incomplete_packet(self) -> None:
        pre_payload = self._pre("tu-explore-stop", "explore")
        pre_payload["workspace_root"] = str(_GOV_ROOT)
        pre = compose_start.compose_host_pre_tool_use(pre_payload)
        self.assertEqual(pre["permission"], "allow", pre)
        start_payload = self._start("tu-explore-stop", "sub-explore-stop")
        start_payload["workspace_root"] = str(_GOV_ROOT)
        start = compose_start.compose_host_subagent_start(start_payload)
        self.assertEqual(start["permission"], "allow", start)
        dispatch = receipts.load_dispatch(str(pre["action_id"]))
        self.assertIsNotNone(dispatch)
        self.assertRegex(str(dispatch.get("base_sha") or ""), r"^[0-9a-fA-F]{40}$")
        out = compose_stop.compose_subagent_stop(
            {
                "subagent_id": "sub-explore-stop",
                "status": "completed",
                "output": "explored the tree; no structured document",
            }
        )
        self.assertEqual(out.get("status"), "RETURNED", out)
        generated = out.get("generated_data") or {}
        self.assertEqual(generated.get("status"), "ACCEPTED_INCOMPLETE", generated)
        self.assertEqual(generated.get("document_status"), "partial", generated)
        ingress = generated.get("ingress_receipt") or {}
        self.assertEqual(ingress.get("source_kind"), "accepted_subagent_result", generated)
        self.assertNotIn("runtime_database", receipts.load_host_correlation("sub-explore-stop"))

    def test_cursor_profile_matches_claude_velocity(self) -> None:
        caps = compose_start._host_native_caps()
        self.assertEqual(caps["max_parallel"], 480)
        self.assertEqual(caps["max_mutation_lanes"], 128)

    def test_three_mutation_lanes_are_admitted(self) -> None:
        first = compose_start.compose_host_pre_tool_use(self._pre("tu-m1", "l9-pr-remediation"))
        second = compose_start.compose_host_pre_tool_use(self._pre("tu-m2", "generalPurpose"))
        third = compose_start.compose_host_pre_tool_use(self._pre("tu-m3", "l9-issue-remediation"))
        self.assertEqual(first["permission"], "allow", first)
        self.assertEqual(second["permission"], "allow", second)
        self.assertEqual(third["permission"], "allow", third)

    def test_five_parallel_tasks_are_admitted(self) -> None:
        for index, subagent_type in enumerate(
            ("l9-recon", "explore", "l9-pr-remediation", "l9-verifier-reviewer", "explore")
        ):
            out = compose_start.compose_host_pre_tool_use(self._pre(f"tu-p{index}", subagent_type))
            self.assertEqual(out["permission"], "allow", (subagent_type, out))

    def test_unknown_type_without_assignment_is_denied(self) -> None:
        out = compose_start.compose_host_pre_tool_use(self._pre("tu-custom", "my-custom-agent"))
        self.assertEqual(out["permission"], "deny", out)
        self.assertIn("allowlisted", out["reason"])

    def test_recorded_fleet_assignment_is_correlated(self) -> None:
        receipts.write_assignment(
            {
                "assignment_id": "remediate-pr504-run1",
                "kind": "remediate",
                "role": "l9-pr-remediation",
                "subagent_role": "l9-pr-remediation",
                "lease_id": "no-root-lease-remediate-pr504-run1",
                "campaign_id": "fleet-cursor-governance",
                "graph_id": "fleet",
                "allowed_paths": ["ops/autonomy/*"],
                "forbidden_paths": [".github/workflows/**"],
                "base_sha": "abc123def456",
            }
        )
        payload = self._pre("tu-fleet", "l9-pr-remediation")
        payload["tool_input"]["prompt"] = "assignment_id: remediate-pr504-run1\nfix the PR"
        out = compose_start.compose_host_pre_tool_use(payload)
        self.assertEqual(out["permission"], "allow", out)
        self.assertEqual(out["action_id"], "remediate-pr504-run1")
        self.assertEqual(out["lease_id"], "no-root-lease-remediate-pr504-run1")
        start = compose_start.compose_host_subagent_start(self._start("tu-fleet", "sub-fleet"))
        self.assertEqual(start["permission"], "allow", start)
        assigned = receipts.load_assignment("remediate-pr504-run1")
        self.assertEqual(assigned["allowed_paths"], ["ops/autonomy/*"])
        self.assertEqual(assigned["base_sha"], "abc123def456")

    def test_stale_uncorrelated_admission_expires(self) -> None:
        from datetime import UTC, datetime, timedelta

        receipts.write_host_admission(
            {
                "tool_use_id": "tu-stale",
                "assignment_id": "host-native-tu-stale",
                "mutation": True,
                "observed_at": (datetime.now(UTC) - timedelta(minutes=5)).isoformat(),
            }
        )
        inflight = receipts.list_in_flight_host_admissions()
        self.assertEqual(inflight, [])
        self.assertIsNone(receipts.load_host_admission("tu-stale"))

    def test_abandoned_start_expires_and_fresh_start_stays(self) -> None:
        from datetime import UTC, datetime, timedelta

        old = (
            datetime.now(UTC) - receipts.HOST_ADMISSION_RUN_TTL - timedelta(minutes=5)
        ).isoformat()
        receipts.write_host_correlation(
            {
                "subagent_id": "sub-abandoned",
                "assignment_id": "host-native-tu-abandoned",
                "tool_use_id": "tu-abandoned",
                "observed_at": old,
            }
        )
        receipts.write_host_admission(
            {
                "tool_use_id": "tu-abandoned",
                "assignment_id": "host-native-tu-abandoned",
                "mutation": True,
                "subagent_type": "l9-pr-remediation",
                "observed_at": old,
            }
        )
        receipts.write_host_correlation(
            {
                "subagent_id": "sub-live",
                "assignment_id": "host-native-tu-live",
                "tool_use_id": "tu-live",
            }
        )
        receipts.write_host_admission(
            {
                "tool_use_id": "tu-live",
                "assignment_id": "host-native-tu-live",
                "mutation": True,
                "subagent_type": "l9-pr-remediation",
            }
        )
        inflight = receipts.list_in_flight_host_admissions()
        self.assertEqual([item.get("tool_use_id") for item in inflight], ["tu-live"])
        self.assertIsNone(receipts.load_host_admission("tu-abandoned"))
        self.assertTrue(receipts.host_stop_path("sub-abandoned").is_file())
        self.assertIsNotNone(receipts.load_host_admission("tu-live"))
        self.assertFalse(receipts.host_stop_path("sub-live").is_file())

    def test_correlation_index_maps_tool_use_and_call_id(self) -> None:
        receipts.write_host_correlation(
            {
                "subagent_id": "sub-idx-1",
                "assignment_id": "host-native-tu-idx",
                "tool_use_id": "tu-idx",
                "tool_call_id": "call-idx-alt",
            }
        )
        index = receipts._load_host_correlation_index()
        self.assertIn("tu-idx", index)
        self.assertIn("call-idx-alt", index)
        self.assertEqual([c.get("subagent_id") for c in index["tu-idx"]], ["sub-idx-1"])
        self.assertTrue(receipts._host_admission_has_start({"tool_use_id": "tu-idx"}, index=index))
        self.assertFalse(receipts._host_admission_has_stop({"tool_use_id": "tu-idx"}, index=index))

    @staticmethod
    def _forced_glob_order(*, reverse: bool):
        """Pin ``Path.glob`` iteration order so the test is independent of the filesystem."""
        original = Path.glob

        def ordered(self_path: Path, pattern: str, *args, **kwargs):
            return iter(sorted(original(self_path, pattern, *args, **kwargs), reverse=reverse))

        return mock.patch.object(Path, "glob", ordered)

    def test_duplicate_correlation_any_stopped_closes_admission(self) -> None:
        """F-06: two correlations share one identifier; only one subagent stopped.

        The pre-index scan answered "any matching correlation stopped" and so
        closed the admission. A one-to-one index keeps whichever receipt the
        directory scan yields last, so the answer would depend on glob order.
        Both orders are forced here: the stopped receipt sorts first in one
        subtest and last in the other, so a last-writer-wins index fails one
        of them regardless of the platform's native ordering.
        """
        cases = (
            ("tool_use_id", "tu-dup", "sub-dup-a-stopped", "sub-dup-z-live"),
            ("tool_call_id", "call-dup", "sub-call-a-stopped", "sub-call-z-live"),
        )
        for key, shared_id, stopped_sub, live_sub in cases:
            receipts.write_host_correlation(
                {
                    "subagent_id": stopped_sub,
                    "assignment_id": f"host-native-{shared_id}",
                    key: shared_id,
                }
            )
            receipts.write_host_correlation(
                {
                    "subagent_id": live_sub,
                    "assignment_id": f"host-native-{shared_id}",
                    key: shared_id,
                }
            )
            receipts.write_host_stop(stopped_sub, {"status": "completed"})
            receipts.write_host_admission(
                {"tool_use_id": shared_id, "assignment_id": f"host-native-{shared_id}"}
            )
            for reverse in (False, True):
                with (
                    self.subTest(key=key, reverse=reverse),
                    self._forced_glob_order(reverse=reverse),
                ):
                    index = receipts._load_host_correlation_index()
                    body = {"tool_use_id": shared_id}
                    self.assertTrue(receipts._host_admission_has_start(body, index=index))
                    self.assertTrue(receipts._host_admission_has_stop(body, index=index))
                    self.assertTrue(receipts._host_admission_has_stop(body))
                    self.assertFalse(receipts._host_admission_expired(body, index=index))
                    self.assertNotIn(
                        shared_id,
                        [a.get("tool_use_id") for a in receipts.list_in_flight_host_admissions()],
                    )
                    self.assertIsNotNone(receipts.load_host_admission(shared_id))
                    self.assertEqual(
                        sorted(c.get("subagent_id") for c in index[shared_id]),
                        sorted((stopped_sub, live_sub)),
                    )

    def test_corrupt_assignment_id_does_not_crash_in_flight(self) -> None:
        receipts.write_host_admission(
            {
                "tool_use_id": "tu-bad",
                "assignment_id": "../../escape",
                "mutation": True,
            }
        )
        inflight = receipts.list_in_flight_host_admissions()
        self.assertTrue(isinstance(inflight, list))


class LifecycleSourceHygieneTests(unittest.TestCase):
    """The admission lock path must not carry session debug instrumentation."""

    def test_receipts_writes_no_machine_local_debug_log(self) -> None:
        source = Path(receipts.__file__).read_text(encoding="utf-8")
        for marker in ("#region agent log", "/Users/", "debug-982472"):
            self.assertNotIn(marker, source)


if __name__ == "__main__":
    unittest.main()
