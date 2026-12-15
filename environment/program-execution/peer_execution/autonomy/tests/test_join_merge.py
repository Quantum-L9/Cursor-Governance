from __future__ import annotations

import sys
import unittest
from pathlib import Path

# unittest discovery (validate_autonomy.py) loads no pytest conftest: bind peer_execution here.
_PROGRAM_EXECUTION = str(Path(__file__).resolve().parents[3])
if _PROGRAM_EXECUTION not in sys.path:
    sys.path.append(_PROGRAM_EXECUTION)

from peer_execution.autonomy.join_controller import evaluate_join  # noqa: E402
from peer_execution.autonomy.merge_coordinator import MergeEvidence, evaluate_merge  # noqa: E402
from peer_execution.autonomy.models import (  # noqa: E402
    ActionRuntime,
    ActionSpec,
    ActionStatus,
    CampaignState,
    JoinBarrier,
)


class JoinAndMergeTests(unittest.TestCase):
    def test_join_requires_proof_and_integration_validation(self) -> None:
        specs = {
            "a": ActionSpec(action_id="a", objective="A"),
            "b": ActionSpec(action_id="b", objective="B"),
        }
        runtime = {
            "a": ActionRuntime(
                status=ActionStatus.VALIDATED,
                proof_bundle={"commit_sha": "1", "validation": "pass"},
            ),
            "b": ActionRuntime(
                status=ActionStatus.VALIDATED,
                proof_bundle={"commit_sha": "2", "validation": "pass"},
            ),
        }
        state = CampaignState("c", "Join", specs, runtime)
        barrier = JoinBarrier(
            join_id="join",
            member_actions=("a", "b"),
            required_proof_keys=("commit_sha", "validation"),
        )
        decision = evaluate_join(
            state,
            barrier,
            conflict_check_passed=True,
            integration_validation_passed=True,
        )
        self.assertTrue(decision.satisfied)
        blocked = evaluate_join(
            state,
            barrier,
            conflict_check_passed=True,
            integration_validation_passed=False,
        )
        self.assertFalse(blocked.satisfied)
        self.assertEqual(blocked.reason, "integration_validation_failed")

    def test_merge_gate_requires_exact_sha_and_all_evidence(self) -> None:
        evidence = MergeEvidence(
            pr_number=42,
            expected_head_sha="abc",
            current_head_sha="abc",
            required_checks={"test": "success", "lint": "success"},
            local_validation_passed=True,
            proof_bundle_complete=True,
            branch_protection_satisfied=True,
        )
        self.assertTrue(evaluate_merge(evidence).eligible)
        stale = MergeEvidence(
            pr_number=42,
            expected_head_sha="abc",
            current_head_sha="def",
            required_checks={"test": "success"},
            local_validation_passed=True,
            proof_bundle_complete=True,
            branch_protection_satisfied=True,
        )
        decision = evaluate_merge(stale)
        self.assertFalse(decision.eligible)
        self.assertIn("head_sha_mismatch_or_missing", decision.reasons)


if __name__ == "__main__":
    unittest.main()
