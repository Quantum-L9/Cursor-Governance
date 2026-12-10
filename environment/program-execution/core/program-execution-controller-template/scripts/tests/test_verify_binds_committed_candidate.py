"""PE-HARDEN: a verdict binds to the committed candidate revision (FACTORY-RELIABILITY-01).

Three live campaign runs (pec-campaign_source-20261208T210548Z-f7d013,
-20261208T211023Z-04bc82, -20261208T211213Z-0a5932) reached PASSED_LOCAL with
outcome "changed" while candidate_sha == base_sha: the Controller verified a
dirty working tree, named HEAD (still the base) as the candidate, and the work
it judged was committed only afterwards, if at all. Publication then found
NOTHING_TO_PUBLISH, or published the unchanged base.

These cases pin the repaired contract:

* the verdict is about a commit -- an uncommitted change never PASSES, and a
  "changed" outcome never names the base as its candidate;
* a dirty tree never yields PASSED_LOCAL, even when the work is also committed;
* a run that changed nothing reports a no-change outcome, never "changed";
* integration (the step publication consumes) refuses any revision other than
  the one the verdict named.
"""

from __future__ import annotations

import json
import subprocess
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Any

from helpers import (
    bootstrap_repo,
    cleanup_worktree,
    prepare_attempt,
    register_contract,
    run_cli,
    write_json,
)

CAMPAIGN_BRANCH = "campaign/test-program"


def _git(repo: Path, *args: str) -> str:
    completed = subprocess.run(
        ["git", "-C", str(repo), *args],
        text=True,
        capture_output=True,
        check=True,
        timeout=30,
    )
    return completed.stdout.strip()


def _amend(worktree: Path, message: str) -> str:
    """Rewrite the verified commit's identity without changing a byte of its tree."""
    _git(
        worktree,
        "-c",
        "user.email=pe@example.com",
        "-c",
        "user.name=pe",
        "commit",
        "--amend",
        "-m",
        message,
    )
    return _git(worktree, "rev-parse", "HEAD")


def _gate_pass(workspace: Path, evidence_id: str) -> None:
    run_cli(
        "evaluate-gate",
        "GATE-001",
        "PASS",
        "--workspace",
        str(workspace),
        "--evidence-id",
        evidence_id,
        "--method",
        "independent verification",
        "--actor",
        "controller",
    )


def _complete(workspace: Path, evidence_id: str, *, expect: int = 0) -> dict[str, Any]:
    return run_cli(
        "complete",
        "TASK-001",
        "--workspace",
        str(workspace),
        "--actor",
        "operator",
        "--evidence-id",
        evidence_id,
        expect=expect,
    )


def _state(workspace: Path) -> str:
    status = run_cli("status", "--workspace", str(workspace))
    return next(item["runtime_state"] for item in status["tasks"] if item["id"] == "TASK-001")


def _no_change_attempt(temp: Path, workspace: Path) -> dict[str, Any]:
    """A worker that writes nothing, on a base where the work is NOT already done."""
    run_cli("claim", "TASK-001", "--workspace", str(workspace), "--holder", "worker")
    run_cli("prepare", "TASK-001", "--workspace", str(workspace))
    rendered = run_cli("render-contract", "TASK-001", "--workspace", str(workspace))
    run_cli("start", "TASK-001", "--workspace", str(workspace), "--actor", "worker")
    contract = json.loads(Path(rendered["contract"]).read_text(encoding="utf-8"))
    receipt = {
        "schema": "program-execution-controller.attempt-receipt.v2",
        "task_id": "TASK-001",
        "contract_digest": contract["contract_digest"],
        "program_digest": contract["program_digest"],
        "base_sha": contract["base_sha"],
        "candidate_sha": None,
        "changed_files": [],
        "validation_results": [
            {"command": command, "status": "PASS", "exit_code": 0, "evidence": "claim"}
            for command in contract["validation_commands"]
        ],
        "produced_evidence": [],
        "residual_unknowns": [],
        "claimed_status": "completed",
    }
    path = write_json(temp / "TASK-001.attempt.json", receipt)
    run_cli("record-attempt", "TASK-001", "--workspace", str(workspace), "--receipt", str(path))
    return run_cli("verify", "TASK-001", "--workspace", str(workspace))


class VerdictBindsCommittedCandidateTests(unittest.TestCase):
    def test_uncommitted_change_with_candidate_at_base_is_not_passed_as_changed(self) -> None:
        """The three live runs' shape: dirty tree, HEAD == base, outcome "changed"."""
        with TemporaryDirectory() as raw:
            temp = Path(raw)
            _, repo, workspace = bootstrap_repo(temp)
            register_contract(temp, workspace)
            prepare_attempt(temp, workspace, commit=False)
            verification = run_cli("verify", "TASK-001", "--workspace", str(workspace))
            self.assertEqual(verification["candidate_sha"], verification["base_sha"])
            self.assertNotEqual(verification["verdict"], "PASSED_LOCAL", verification["gates"])
            self.assertEqual(verification["gates"]["candidate_committed"], "FAIL")
            self.assertNotEqual(verification["outcome"], "changed")
            cleanup_worktree(repo, workspace)

    def test_dirty_tree_never_passes_even_over_committed_work(self) -> None:
        with TemporaryDirectory() as raw:
            temp = Path(raw)
            _, repo, workspace = bootstrap_repo(temp)
            register_contract(temp, workspace)
            _contract, prepared = prepare_attempt(temp, workspace)
            worktree = Path(prepared["worktree"])
            # Committed work, then more bytes the commit does not carry.
            (worktree / "docs" / "result.txt").write_text("ok\nuncommitted\n", encoding="utf-8")
            verification = run_cli("verify", "TASK-001", "--workspace", str(workspace))
            self.assertNotEqual(verification["verdict"], "PASSED_LOCAL", verification["gates"])
            self.assertEqual(verification["gates"]["candidate_committed"], "FAIL")
            cleanup_worktree(repo, workspace)

    def test_untracked_file_beside_committed_work_never_passes(self) -> None:
        with TemporaryDirectory() as raw:
            temp = Path(raw)
            _, repo, workspace = bootstrap_repo(temp)
            register_contract(temp, workspace)
            _contract, prepared = prepare_attempt(temp, workspace)
            worktree = Path(prepared["worktree"])
            (worktree / "docs" / "stray.txt").write_text("untracked\n", encoding="utf-8")
            verification = run_cli("verify", "TASK-001", "--workspace", str(workspace))
            self.assertNotEqual(verification["verdict"], "PASSED_LOCAL", verification["gates"])
            self.assertEqual(verification["gates"]["candidate_committed"], "FAIL")
            cleanup_worktree(repo, workspace)

    def test_committed_change_passes_bound_to_its_own_revision(self) -> None:
        with TemporaryDirectory() as raw:
            temp = Path(raw)
            _, repo, workspace = bootstrap_repo(temp)
            register_contract(temp, workspace)
            _contract, prepared = prepare_attempt(temp, workspace)
            worktree = Path(prepared["worktree"])
            verification = run_cli("verify", "TASK-001", "--workspace", str(workspace))
            self.assertEqual(verification["verdict"], "PASSED_LOCAL", verification["gates"])
            self.assertEqual(verification["outcome"], "changed")
            self.assertEqual(verification["gates"]["candidate_committed"], "PASS")
            self.assertNotEqual(verification["candidate_sha"], verification["base_sha"])
            self.assertEqual(verification["candidate_sha"], _git(worktree, "rev-parse", "HEAD"))
            cleanup_worktree(repo, workspace)

    def test_a_run_that_changed_nothing_reports_no_change(self) -> None:
        with TemporaryDirectory() as raw:
            temp = Path(raw)
            _, repo, workspace = bootstrap_repo(temp)
            register_contract(temp, workspace)
            verification = _no_change_attempt(temp, workspace)
            self.assertEqual(verification["verdict"], "FAILED", verification["gates"])
            self.assertEqual(verification["candidate_sha"], verification["base_sha"])
            self.assertEqual(verification["outcome"], "no_change")
            cleanup_worktree(repo, workspace)


class PublicationConsumesVerifiedRevisionTests(unittest.TestCase):
    """Integration -- what campaign publication consumes -- takes only the verified commit."""

    def _verified(self, temp: Path) -> tuple[Path, Path, Path, dict[str, Any]]:
        _, repo, workspace = bootstrap_repo(temp)
        _git(repo, "branch", CAMPAIGN_BRANCH, "HEAD")
        register_contract(temp, workspace)
        _contract, prepared = prepare_attempt(temp, workspace)
        verification = run_cli("verify", "TASK-001", "--workspace", str(workspace))
        self.assertEqual(verification["verdict"], "PASSED_LOCAL", verification["gates"])
        return repo, workspace, Path(prepared["worktree"]), verification

    def test_the_verified_revision_integrates(self) -> None:
        with TemporaryDirectory() as raw:
            repo, workspace, _worktree, verification = self._verified(Path(raw))
            _gate_pass(workspace, verification["evidence_id"])
            done = _complete(workspace, verification["evidence_id"])
            self.assertEqual(done["status"], "COMPLETED")
            self.assertEqual(done["integration"]["candidate_sha"], verification["candidate_sha"])
            cleanup_worktree(repo, workspace)

    def test_a_revision_other_than_the_verified_one_is_refused(self) -> None:
        """Same paths, same bytes, different commit: still not the verified revision."""
        with TemporaryDirectory() as raw:
            repo, workspace, worktree, verification = self._verified(Path(raw))
            moved = _amend(worktree, "rewritten after the verdict")
            self.assertNotEqual(moved, verification["candidate_sha"])
            _gate_pass(workspace, verification["evidence_id"])
            refused = _complete(workspace, verification["evidence_id"], expect=2)
            self.assertIn("not the verified revision", refused["error"])
            self.assertEqual(_state(workspace), "PASSED_LOCAL")
            self.assertEqual(
                _git(repo, "rev-parse", CAMPAIGN_BRANCH), _git(repo, "rev-parse", "HEAD")
            )
            cleanup_worktree(repo, workspace)


if __name__ == "__main__":
    unittest.main()
