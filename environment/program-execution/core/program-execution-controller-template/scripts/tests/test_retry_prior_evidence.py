"""A retry carries the prior attempt's failing verification evidence (#1451).

Before this, attempt N+1's Rendered Contract and Worker Brief were rendered as
if attempt N had never run, so an operator hand-wrote a RETRY NOTE into the
next window. The evidence now comes from the canonical verification receipt
the Controller recorded for the earlier attempt.
"""

from __future__ import annotations

import json
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from helpers import bootstrap_repo, cleanup_worktree, prepare_attempt, register_contract, run_cli


def _render(workspace: Path) -> tuple[dict, str]:
    run_cli("claim", "TASK-001", "--workspace", str(workspace), "--holder", "worker")
    run_cli("prepare", "TASK-001", "--workspace", str(workspace))
    rendered = run_cli("render-contract", "TASK-001", "--workspace", str(workspace))
    contract = json.loads(Path(rendered["contract"]).read_text(encoding="utf-8"))
    return contract, Path(rendered["worker_brief"]).read_text(encoding="utf-8")


def _fresh(workspace: Path, repo: Path, reason: str) -> None:
    run_cli(
        "fresh-workspace",
        "--workspace",
        str(workspace),
        "--repository",
        str(repo),
        "--task-id",
        "TASK-001",
        "--actor",
        "make-campaign",
        "--reason",
        reason,
    )


class RetryPriorEvidenceTests(unittest.TestCase):
    def test_first_attempt_carries_no_prior_evidence(self) -> None:
        with TemporaryDirectory() as raw:
            temp = Path(raw)
            _, repo, workspace = bootstrap_repo(temp)
            register_contract(temp, workspace)
            contract, brief = _render(workspace)
            self.assertEqual(contract["attempt_number"], 1)
            self.assertNotIn("prior_attempt_evidence", contract)
            self.assertNotIn("Prior attempt evidence", brief)
            cleanup_worktree(repo, workspace)

    def test_retry_contract_and_brief_carry_the_failing_validation(self) -> None:
        with TemporaryDirectory() as raw:
            temp = Path(raw)
            _, repo, workspace = bootstrap_repo(temp)
            register_contract(temp, workspace)
            first, prepared = prepare_attempt(temp, workspace)
            # The worker claimed PASS; the Controller's own run disagrees.
            (Path(prepared["worktree"]) / "docs/result.txt").write_text("wrong\n", encoding="utf-8")
            verified = run_cli("verify", "TASK-001", "--workspace", str(workspace))
            self.assertEqual(verified["verdict"], "FAILED")
            _fresh(workspace, repo, "verification failed; retry")

            contract, brief = _render(workspace)
            self.assertEqual(contract["attempt_number"], 2)
            prior = contract["prior_attempt_evidence"]
            self.assertEqual(prior["status"], "AVAILABLE")
            self.assertEqual(prior["attempt_number"], 1)
            self.assertEqual(prior["verdict"], "FAILED")
            self.assertEqual(prior["evidence_id"], "EVID-RUNTIME-TASK-001-001")
            self.assertTrue(prior["receipt_digest"])
            self.assertEqual(prior["failing_gates"].get("validation"), "FAIL")
            [failing] = prior["failing_validations"]
            self.assertEqual(failing["command"], first["validation_commands"][0])
            self.assertEqual(failing["status"], "FAIL")
            self.assertNotEqual(failing["exit_code"], 0)
            self.assertIn("AssertionError", failing["stderr_tail"])
            # The brief a worker reads names the same failure.
            self.assertIn("Prior attempt evidence (attempt 1, verdict FAILED", brief)
            self.assertIn(first["validation_commands"][0], brief)
            self.assertIn("AssertionError", brief)
            self.assertIn(prior["receipt_digest"], brief)
            cleanup_worktree(repo, workspace)

    def test_retry_without_a_recorded_verification_says_so(self) -> None:
        with TemporaryDirectory() as raw:
            temp = Path(raw)
            _, repo, workspace = bootstrap_repo(temp)
            register_contract(temp, workspace)
            _render(workspace)
            run_cli("start", "TASK-001", "--workspace", str(workspace), "--actor", "worker")
            run_cli(
                "fail",
                "TASK-001",
                "--workspace",
                str(workspace),
                "--reason",
                "provider window died",
                "--actor",
                "make-campaign",
            )
            _fresh(workspace, repo, "peer attempt ended KNOWN_TERMINAL")
            contract, brief = _render(workspace)
            self.assertEqual(contract["attempt_number"], 2)
            self.assertEqual(contract["prior_attempt_evidence"]["status"], "UNAVAILABLE")
            self.assertIn("- UNAVAILABLE:", brief)
            cleanup_worktree(repo, workspace)


if __name__ == "__main__":
    unittest.main()
