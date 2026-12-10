"""P1-D: scope-disjoint parallel mutation on one target lineage (owner D2 = A).

Spec: docs/campaigns/pec-hardening-2026-12/lanes/P1-D.md. The default (one
mutating task per lineage) must behave exactly as before; the opt-in admits
several mutating tasks on one lineage only with a recorded disjointness proof,
and every case the proof cannot establish serializes.
"""

from __future__ import annotations

import importlib.util
import json
import shutil
import subprocess
import sys
import tempfile
import threading
import unittest
from pathlib import Path
from typing import Any
from unittest.mock import patch

import yaml

PE_ROOT = Path(__file__).resolve().parents[2]
if str(PE_ROOT) not in sys.path:
    sys.path.append(str(PE_ROOT))

from peer_execution.autonomy import scope_disjoint, sequence_allocator  # noqa: E402
from peer_execution.autonomy.models import ConcurrencyBudget, ResourceLock  # noqa: E402
from peer_execution.autonomy.resource_locks import locks_conflict, scope_key  # noqa: E402

RUN_CAMPAIGN = PE_ROOT / "scripts/run_campaign.py"
VALIDATE_AUTONOMY = PE_ROOT / "peer_execution/autonomy/validate_autonomy.py"
POLICY = PE_ROOT / "registry/EXECUTION_CONCURRENCY_POLICY.yaml"
CAMPAIGN = "p1d-test-v1"


def _load(path: Path, name: str) -> Any:
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


def _git(repo: Path, *args: str) -> str:
    return subprocess.run(
        ["git", "-C", str(repo), *args], check=True, capture_output=True, text=True
    ).stdout.strip()


def _repo(root: Path, files: list[str]) -> Path:
    repo = root / "target"
    repo.mkdir()
    _git(repo, "init", "-q", "-b", "main")
    _git(repo, "config", "user.email", "t@example.invalid")
    _git(repo, "config", "user.name", "t")
    for rel in files:
        path = repo / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(f"{rel}\n", encoding="utf-8")
    _git(repo, "add", "-A")
    _git(repo, "commit", "-q", "-m", "base")
    _git(repo, "branch", f"campaign/{CAMPAIGN}")
    return repo


def _task(
    task_id: str,
    *paths: str,
    read_only: bool = False,
    validation: tuple[str, ...] = ("true",),
) -> dict[str, Any]:
    return {
        "id": task_id,
        "title": task_id,
        "target_id": "TARGET-001",
        "execution_kind": "read_only" if read_only else "repo_local",
        "required_validation_commands": list(validation),
        "source": {"outputs": [{"location": path} for path in paths]},
    }


def _policy(enabled: bool, limit: int) -> dict[str, Any]:
    policy = yaml.safe_load(POLICY.read_text(encoding="utf-8"))
    policy["scope_disjoint_mutation"] = {"enabled": enabled, "max_concurrent_per_lineage": limit}
    return policy


class _Planner(unittest.TestCase):
    """Plans a batch of the real scheduler over a real git target."""

    files = ["docs/a.md", "docs/b.md", "src/x.py", "src/y.py"]

    def setUp(self) -> None:
        self.mod = _load(RUN_CAMPAIGN, "run_campaign_p1d_test")
        self.tmp = Path(tempfile.mkdtemp())
        self.repo = _repo(self.tmp, self.files)
        self.workspace = self.tmp / "workspace"
        self.workspace.mkdir()

    def tearDown(self) -> None:
        shutil.rmtree(self.tmp, ignore_errors=True)

    def _plan(self, tasks: list[dict[str, Any]], *, policy: dict[str, Any], repo: Path | None):
        budget = ConcurrencyBudget(total_lanes=8, mutation_lanes=8)
        with (
            patch.object(self.mod, "_concurrency_policy", return_value=policy),
            patch.object(self.mod, "_peer_concurrency_budget", return_value=budget),
            patch.object(self.mod, "_task_repository_path", return_value=repo),
        ):
            return self.mod.plan_peer_task_batch(CAMPAIGN, tasks, {}, workspace=self.workspace)


class ScopeDisjointBatchTests(_Planner):
    def test_two_disjoint_tasks_run_in_one_batch_with_a_recorded_proof(self) -> None:
        tasks = [_task("TASK-001", "docs/a.md"), _task("TASK-002", "src/**")]
        plan = self._plan(tasks, policy=_policy(True, 2), repo=self.repo)
        self.assertEqual(sorted(plan.selected), ["TASK-001", "TASK-002"])
        group = plan.groups["TARGET-001"]
        self.assertEqual(sorted(group["tasks"]), ["TASK-001", "TASK-002"])
        proof = json.loads((self.workspace / group["citation"]["proof"]).read_text())
        self.assertEqual(proof["schema"], "l9.campaign-scope-disjointness.v1")
        self.assertTrue(proof["disjoint"])
        self.assertEqual(proof["base_sha"], _git(self.repo, "rev-parse", f"campaign/{CAMPAIGN}"))
        self.assertEqual(proof["expanded_files"]["TASK-002"], ["src/x.py", "src/y.py"])
        for task_id in ("TASK-001", "TASK-002"):
            cited = self.workspace / "receipts/scope-disjointness/dispatch" / f"{task_id}.json"
            self.assertEqual(
                json.loads(cited.read_text())["proof_digest"], group["citation"]["proof_digest"]
            )

    def test_overlapping_scopes_serialize(self) -> None:
        tasks = [_task("TASK-001", "src/**"), _task("TASK-002", "src/x.py")]
        plan = self._plan(tasks, policy=_policy(True, 2), repo=self.repo)
        self.assertEqual(len(plan.selected), 1)
        self.assertEqual(plan.groups, {})

    def test_new_files_that_would_collide_serialize(self) -> None:
        """Neither file exists yet; the pattern check still finds the collision."""
        tasks = [_task("TASK-001", "docs/new/*.md"), _task("TASK-002", "docs/new/c.md")]
        plan = self._plan(tasks, policy=_policy(True, 2), repo=self.repo)
        self.assertEqual(len(plan.selected), 1)

    def test_whole_repository_pattern_serializes(self) -> None:
        tasks = [_task("TASK-001", "**"), _task("TASK-002", "docs/a.md")]
        plan = self._plan(tasks, policy=_policy(True, 2), repo=self.repo)
        self.assertEqual(len(plan.selected), 1)
        self.assertEqual(plan.groups, {})

    def test_missing_proof_serializes(self) -> None:
        """No repository and no base: nothing to prove against, so exclusive locks."""
        tasks = [_task("TASK-001", "docs/a.md"), _task("TASK-002", "src/x.py")]
        plan = self._plan(tasks, policy=_policy(True, 2), repo=None)
        self.assertEqual(len(plan.selected), 1)
        _git(self.repo, "branch", "-D", f"campaign/{CAMPAIGN}")
        plan = self._plan(tasks, policy=_policy(True, 2), repo=self.repo)
        self.assertEqual(len(plan.selected), 1)
        self.assertFalse((self.workspace / "receipts/scope-disjointness").exists())

    def test_a_task_with_no_validation_command_never_shares_a_lineage(self) -> None:
        """Audit P1-D: fan-in would have nothing to re-run, so it keeps the exclusive lock."""
        tasks = [_task("TASK-001", "docs/a.md", validation=()), _task("TASK-002", "src/x.py")]
        plan = self._plan(tasks, policy=_policy(True, 2), repo=self.repo)
        self.assertEqual(len(plan.selected), 1)
        self.assertEqual(plan.groups, {})

    def test_group_is_capped_at_the_declared_limit(self) -> None:
        tasks = [_task(f"TASK-00{n}", f"docs/{n}.md") for n in range(1, 5)]
        plan = self._plan(tasks, policy=_policy(True, 3), repo=self.repo)
        self.assertEqual(len(plan.selected), 3)

    def test_opting_out_behaves_exactly_as_before(self) -> None:
        """PEC-CONCURRENCY-ON made scope-disjoint mutation the shipped default; switching
        it off still restores the one-writer-per-lineage behaviour exactly."""
        tasks = [
            _task("TASK-001", "docs/a.md"),
            _task("TASK-002", "src/x.py"),
            _task("TASK-003", "docs/b.md", read_only=True),
        ]
        off = _policy(False, 1)
        plan = self._plan(tasks, policy=off, repo=self.repo)
        self.assertEqual(plan.selected, ["TASK-001"])
        self.assertEqual(plan.groups, {})
        # The block declared but switched off is the opt-out too, whatever its limit.
        plan = self._plan(tasks, policy=_policy(False, 8), repo=self.repo)
        self.assertEqual(plan.selected, ["TASK-001"])
        # And no scope lock is ever declared when switched off.
        with patch.object(self.mod, "_concurrency_policy", return_value=off):
            state = self.mod._peer_batch_state(CAMPAIGN, tasks, {})
        keys = [lock.key for spec in state.action_specs.values() for lock in spec.resources]
        self.assertFalse(any(key.startswith("scope:") for key in keys))
        self.assertIn("target-lineage:TARGET-001", keys)

    def test_reader_still_waits_for_a_proven_writer(self) -> None:
        tasks = [
            _task("TASK-001", "docs/a.md"),
            _task("TASK-002", "src/x.py"),
            _task("TASK-003", "docs/b.md", read_only=True),
        ]
        plan = self._plan(tasks, policy=_policy(True, 2), repo=self.repo)
        self.assertEqual(sorted(plan.selected), ["TASK-001", "TASK-002"])


class LockOverlapTests(unittest.TestCase):
    def test_scope_locks_overlap_glob_aware_on_one_target(self) -> None:
        wide = ResourceLock(key=scope_key("T1", "src/**"), mode="write")
        narrow = ResourceLock(key=scope_key("T1", "src/a.py"), mode="write")
        other = ResourceLock(key=scope_key("T1", "docs/a.md"), mode="write")
        self.assertTrue(locks_conflict(wide, narrow))
        self.assertFalse(locks_conflict(narrow, other))

    def test_scope_locks_on_different_targets_never_conflict(self) -> None:
        left = ResourceLock(key=scope_key("T1", "src/**"), mode="write")
        right = ResourceLock(key=scope_key("T2", "src/**"), mode="write")
        self.assertFalse(locks_conflict(left, right))

    def test_reader_scope_lock_conflicts_with_writer_but_not_reader(self) -> None:
        reader = ResourceLock(key=scope_key("T1", "**"), mode="read")
        writer = ResourceLock(key=scope_key("T1", "docs/a.md"), mode="write")
        self.assertTrue(locks_conflict(reader, writer))
        self.assertFalse(
            locks_conflict(reader, ResourceLock(key=scope_key("T1", "**"), mode="read"))
        )

    def test_other_keys_keep_exact_equality(self) -> None:
        self.assertFalse(
            locks_conflict(
                ResourceLock(key="path:src/**", mode="write"),
                ResourceLock(key="path:src/a.py", mode="write"),
            )
        )
        self.assertTrue(
            locks_conflict(
                ResourceLock(key="target-lineage:T1", mode="write"),
                ResourceLock(key="target-lineage:T1", mode="read"),
            )
        )


class PolicyValidatorTests(unittest.TestCase):
    """Both validators refuse what the policy does not allow."""

    def setUp(self) -> None:
        self.mod = _load(RUN_CAMPAIGN, "run_campaign_p1d_policy")
        self.tmp = Path(tempfile.mkdtemp())

    def tearDown(self) -> None:
        shutil.rmtree(self.tmp, ignore_errors=True)

    def _validate_autonomy(self, policy: dict[str, Any]) -> list[str]:
        """validate_autonomy.py against this policy, in a copy of its layout."""
        here = self.tmp / "peer_execution" / "autonomy"
        here.mkdir(parents=True, exist_ok=True)
        shutil.copy(PE_ROOT / "peer_execution/autonomy/scope_disjoint.py", here)
        # PEC-VELOCITY: the validator also judges the campaign_host block by this sibling.
        shutil.copy(PE_ROOT / "peer_execution/autonomy/campaign_host.py", here)
        (self.tmp / "registry").mkdir(exist_ok=True)
        (self.tmp / "registry/EXECUTION_CONCURRENCY_POLICY.yaml").write_text(
            yaml.safe_dump(policy), encoding="utf-8"
        )
        module = _load(VALIDATE_AUTONOMY, "validate_autonomy_p1d")
        with patch.object(module, "HERE", here):
            return module._concurrency_policy_failures()

    def _runner_refuses(self, policy: dict[str, Any]) -> bool:
        try:
            self.mod.scope_disjoint_lineage_limit(policy)
        except self.mod.CampaignError:
            return True
        return False

    def test_n9_is_refused_by_both_validators(self) -> None:
        policy = _policy(True, 9)
        self.assertTrue(self._runner_refuses(policy))
        self.assertTrue(any("1..8" in item for item in self._validate_autonomy(policy)))

    def test_out_of_range_and_wrong_types_are_refused_by_both(self) -> None:
        for block in (
            {"enabled": True, "max_concurrent_per_lineage": 0},
            {"enabled": True, "max_concurrent_per_lineage": True},
            {"enabled": "yes", "max_concurrent_per_lineage": 2},
            {"enabled": True},
        ):
            with self.subTest(block=block):
                policy = _policy(True, 2)
                policy["scope_disjoint_mutation"] = block
                self.assertTrue(self._runner_refuses(policy))
                self.assertTrue(self._validate_autonomy(policy))

    def test_unknown_field_is_refused_by_both(self) -> None:
        policy = _policy(True, 2)
        policy["scope_disjoint_mutation"]["max_total"] = 4
        self.assertTrue(self._runner_refuses(policy))
        self.assertTrue(any("max_total" in item for item in self._validate_autonomy(policy)))

    def test_valid_opt_in_and_the_shipped_default_are_accepted_by_both(self) -> None:
        for policy in (_policy(True, 8), _policy(True, 1), yaml.safe_load(POLICY.read_text())):
            with self.subTest(policy=policy.get("scope_disjoint_mutation")):
                self.assertFalse(self._runner_refuses(policy))
                self.assertEqual(self._validate_autonomy(policy), [])
        self.assertEqual(self.mod.scope_disjoint_lineage_limit(_policy(True, 8)), 8)
        self.assertEqual(self.mod.scope_disjoint_lineage_limit(_policy(False, 8)), 1)

    def test_lineage_limit_above_one_is_still_refused(self) -> None:
        policy = yaml.safe_load(POLICY.read_text(encoding="utf-8"))
        policy["limits"]["max_mutating_dispatches_per_target_lineage"] = 2
        self.assertTrue(any("only 1" in item for item in self._validate_autonomy(policy)))


def _entry(
    commands: list[tuple[str, str]],
    *,
    tasks: tuple[str, ...] = ("TASK-001", "TASK-002"),
    base_sha: str | None = None,
    allocations: dict[str, list[int]] | None = None,
) -> dict[str, Any]:
    return {
        "target": "TARGET-001",
        "tasks": list(tasks),
        "base_sha": base_sha,
        "commands": [list(item) for item in commands],
        "allocations": allocations or {},
        "status": "pending",
    }


class CombinedHeadRevalidationTests(_Planner):
    def _revalidate(self, entry: dict[str, Any]) -> dict[str, Any]:
        with patch.object(self.mod, "_task_repository_path", return_value=self.repo):
            return self.mod.revalidate_combined_head(self.workspace, CAMPAIGN, entry)

    def _commit_on_campaign(self, *files: str) -> str:
        """Advance campaign/<id> as fan-in would, returning the old head."""
        base = _git(self.repo, "rev-parse", f"campaign/{CAMPAIGN}")
        _git(self.repo, "checkout", "-q", f"campaign/{CAMPAIGN}")
        for rel in files:
            path = self.repo / rel
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(rel, encoding="utf-8")
        _git(self.repo, "add", "-A")
        _git(self.repo, "commit", "-q", "-m", "fan-in")
        _git(self.repo, "checkout", "-q", "main")
        return base

    def test_passing_combined_head_is_recorded(self) -> None:
        receipt = self._revalidate(
            _entry([("TASK-001", "test -f docs/a.md"), ("TASK-002", "test -f src/x.py")])
        )
        self.assertEqual(receipt["status"], "PASS")
        self.assertEqual(
            receipt["combined_head"], _git(self.repo, "rev-parse", f"campaign/{CAMPAIGN}")
        )
        self.assertTrue(
            (self.workspace / "receipts/fan-in" / f"{receipt['combined_head']}.json").is_file()
        )
        self.assertNotIn("fan-in", _git(self.repo, "worktree", "list"))

    def test_failing_combined_head_blocks_the_next_batch(self) -> None:
        with self.assertRaises(self.mod.CampaignError) as raised:
            self._revalidate(_entry([("TASK-001", "test -f docs/a.md"), ("TASK-002", "false")]))
        self.assertEqual(raised.exception.error_code, "COMBINED_HEAD_VALIDATION_FAILED")
        self.assertIn("next batch is blocked", str(raised.exception))
        self.assertNotIn("fan-in", _git(self.repo, "worktree", "list"))

    def test_missing_integration_branch_blocks_rather_than_skips(self) -> None:
        _git(self.repo, "branch", "-D", f"campaign/{CAMPAIGN}")
        with self.assertRaises(self.mod.CampaignError) as raised:
            self._revalidate(_entry([("TASK-001", "true")]))
        self.assertEqual(raised.exception.error_code, "COMBINED_HEAD_UNVALIDATED")

    def test_checkout_resolves_like_a_consumer_task_worktree(self) -> None:
        """Codex P2: the combined checkout gets the consumer project's environment."""
        exec_env = self.mod.load_pec_module("exec_env")
        seen: list[Path] = []
        real = exec_env.resolve_exec_env

        def _spy(cwd: Path | None = None) -> Any:
            seen.append(Path(cwd))
            return real(cwd)

        with patch.object(exec_env, "resolve_exec_env", _spy):
            self._revalidate(_entry([("TASK-001", "true")]))
        self.assertEqual(seen[0].parent, self.workspace / "worktrees")
        self.assertTrue(seen[0].name.startswith("fan-in-"))
        under_l9 = Path.home() / ".l9" / "programs" / CAMPAIGN / "worktrees" / seen[0].name
        self.assertTrue(exec_env.is_consumer_task_worktree(under_l9))

    def test_colliding_adr_identities_fail_fan_in(self) -> None:
        """Codex P2 / G6b: two files the batch added must not share a number."""
        base = self._commit_on_campaign(
            "docs/decisions/ADR-0001-alpha.md", "docs/adr/ADR-0001-beta.md"
        )
        with self.assertRaises(self.mod.CampaignError) as raised:
            self._revalidate(_entry([("TASK-001", "true")], base_sha=base))
        self.assertIn("reuses adr 1", str(raised.exception))

    def test_an_unallocated_adr_number_fails_fan_in(self) -> None:
        base = self._commit_on_campaign("docs/decisions/ADR-0009-alpha.md")
        with self.assertRaises(self.mod.CampaignError) as raised:
            self._revalidate(
                _entry([("TASK-001", "true")], base_sha=base, allocations={"TASK-001": [1]})
            )
        self.assertIn("not allocated", str(raised.exception))

    def test_allocated_adr_numbers_pass_fan_in(self) -> None:
        base = self._commit_on_campaign(
            "docs/decisions/ADR-0001-alpha.md", "docs/adr/ADR-0002-beta.md"
        )
        receipt = self._revalidate(
            _entry(
                [("TASK-001", "true")],
                base_sha=base,
                allocations={"TASK-001": [1], "TASK-002": [2]},
            )
        )
        self.assertEqual(receipt["identity_violations"], [])


class FanInBarrierTests(_Planner):
    """Codex P1: the combined-head barrier survives an interruption and a resume."""

    def _record(self, *commands: str) -> None:
        plan = self.mod.PeerBatchPlan(
            selected=["TASK-001", "TASK-002"],
            groups={
                "TARGET-001": {
                    "tasks": ["TASK-001", "TASK-002"],
                    "citation": {"base_sha": None},
                    "sequence_allocations": {},
                }
            },
        )
        units = [
            {"task_id": "TASK-001", "contract": {"validation_commands": list(commands)}},
            {"task_id": "TASK-002", "contract": {"validation_commands": []}},
        ]
        self.mod.record_fan_in_barrier(self.workspace, plan, units)

    def _enforce(self, states: dict[str, str]) -> set[str]:
        with patch.object(self.mod, "_task_repository_path", return_value=self.repo):
            return self.mod.enforce_fan_in_barrier(self.workspace, CAMPAIGN, states)

    def _status(self) -> str:
        barrier = json.loads((self.workspace / "runtime/fan-in-barrier.json").read_text())
        return barrier["entries"][0]["status"]

    def test_pending_batch_only_lets_its_own_tasks_run(self) -> None:
        self._record("true")
        waiting = self._enforce({"TASK-001": "COMPLETED", "TASK-002": "SUBMITTED"})
        self.assertEqual(waiting, {"TASK-001", "TASK-002"})
        self.assertEqual(self._status(), "pending")

    def test_completed_batch_is_validated_on_resume_and_then_released(self) -> None:
        self._record("true")
        done = {"TASK-001": "COMPLETED", "TASK-002": "COMPLETED"}
        self.assertEqual(self._enforce(done), set())
        self.assertEqual(self._status(), "passed")
        self.assertEqual(self._enforce(done), set())

    def test_a_failed_barrier_blocks_every_later_resume(self) -> None:
        self._record("false")
        done = {"TASK-001": "COMPLETED", "TASK-002": "COMPLETED"}
        with self.assertRaises(self.mod.CampaignError):
            self._enforce(done)
        self.assertEqual(self._status(), "failed")
        # The resume sees every task COMPLETED, yet still cannot declare success.
        with self.assertRaises(self.mod.CampaignError) as raised:
            self._enforce(done)
        self.assertEqual(raised.exception.error_code, "COMBINED_HEAD_VALIDATION_FAILED")

    def test_a_failed_barrier_is_not_rerun_without_a_recorded_retry(self) -> None:
        """Audit judgement: a pass after a failure is never silent."""
        self._record("test -f fixed.txt")
        done = {"TASK-001": "COMPLETED", "TASK-002": "COMPLETED"}
        with self.assertRaises(self.mod.CampaignError):
            self._enforce(done)
        # The cause goes away, yet a plain resume still refuses: no silent re-run.
        _git(self.repo, "checkout", "-q", f"campaign/{CAMPAIGN}")
        (self.repo / "fixed.txt").write_text("ok\n", encoding="utf-8")
        _git(self.repo, "add", "fixed.txt")
        _git(self.repo, "commit", "-q", "-m", "fix")
        _git(self.repo, "checkout", "-q", "main")
        with self.assertRaises(self.mod.CampaignError):
            self._enforce(done)
        self.assertEqual(self._status(), "failed")
        # A retry with no actor or reason is refused.
        for actor, reason in (("", "flaky"), ("operator", " ")):
            with self.assertRaises(self.mod.CampaignError):
                self.mod.request_fan_in_retry(self.workspace, actor=actor, reason=reason)
        # The explicit retry re-runs it, and the pass is recorded against it.
        self.mod.request_fan_in_retry(
            self.workspace, actor="operator", reason="fixed.txt landed on the campaign branch"
        )
        self.assertEqual(self._enforce(done), set())
        barrier = json.loads((self.workspace / "runtime/fan-in-barrier.json").read_text())
        entry = barrier["entries"][0]
        self.assertEqual(entry["status"], "passed")
        self.assertEqual(entry["retries"][0]["actor"], "operator")
        self.assertEqual(entry["retries"][0]["outcome"], "PASS")

    def test_a_retry_that_fails_again_is_recorded_and_still_blocks(self) -> None:
        self._record("false")
        done = {"TASK-001": "COMPLETED", "TASK-002": "COMPLETED"}
        with self.assertRaises(self.mod.CampaignError):
            self._enforce(done)
        self.mod.request_fan_in_retry(self.workspace, actor="operator", reason="suspected flake")
        with self.assertRaises(self.mod.CampaignError):
            self._enforce(done)
        barrier = json.loads((self.workspace / "runtime/fan-in-barrier.json").read_text())
        entry = barrier["entries"][0]
        self.assertEqual(entry["status"], "failed")
        self.assertTrue(entry["retries"][0]["outcome"].startswith("FAIL"))

    def test_a_retry_needs_a_failed_barrier(self) -> None:
        with self.assertRaises(self.mod.CampaignError):
            self.mod.request_fan_in_retry(self.workspace, actor="operator", reason="nothing")

    def test_no_barrier_under_the_default(self) -> None:
        self.mod.record_fan_in_barrier(
            self.workspace, self.mod.PeerBatchPlan(selected=["TASK-001"]), []
        )
        self.assertFalse((self.workspace / "runtime/fan-in-barrier.json").exists())
        self.assertEqual(self._enforce({"TASK-001": "COMPLETED"}), set())


class ProofTests(unittest.TestCase):
    def test_matcher_is_root_anchored(self) -> None:
        self.assertTrue(scope_disjoint.path_allowed("tests/x.py", ["tests/x.py"]))
        self.assertFalse(scope_disjoint.path_allowed("a/tests/x.py", ["tests/x.py"]))

    def test_expansion_error_yields_no_proof(self) -> None:
        with tempfile.TemporaryDirectory() as raw:
            repo = _repo(Path(raw), ["a.md"])
            proof = scope_disjoint.prove_scope_disjointness(
                repo, "0" * 40, {"T1": ["a.md"], "T2": ["b.md"]}
            )
        self.assertFalse(proof["disjoint"])
        self.assertIn("scope expansion failed", proof["error"])


class SequenceAllocationTests(_Planner):
    """G6b: parallel tasks never receive the same sequential (ADR) number."""

    files = [
        "docs/a.md",
        "docs/decisions/ADR-0007-existing.md",
        "docs/adr/ADR-0012-older.md",
        "src/x.py",
    ]

    def test_two_parallel_tasks_receive_distinct_numbers_above_the_base(self) -> None:
        tasks = [
            _task("TASK-001", "docs/decisions/alpha/**"),
            _task("TASK-002", "docs/adr/beta/**"),
        ]
        plan = self._plan(tasks, policy=_policy(True, 2), repo=self.repo)
        self.assertEqual(sorted(plan.selected), ["TASK-001", "TASK-002"])
        allocated = plan.groups["TARGET-001"]["sequence_allocations"]
        numbers = sorted(number for values in allocated.values() for number in values)
        self.assertEqual(numbers, [13, 14])  # above ADR-0012, the highest in the base tree
        ledger = json.loads((self.workspace / sequence_allocator.LEDGER_RELATIVE).read_text())
        self.assertEqual(sorted(ledger["lineages"]["TARGET-001"]["adr"].values()), [13, 14])
        for task_id in ("TASK-001", "TASK-002"):
            cited = self.workspace / "receipts/sequence-allocations/dispatch" / f"{task_id}.json"
            self.assertEqual(json.loads(cited.read_text())["numbers"], allocated[task_id])

    def test_two_tasks_naming_the_same_new_number_serialize(self) -> None:
        tasks = [
            _task("TASK-001", "docs/decisions/ADR-0013-alpha.md"),
            _task("TASK-002", "docs/decisions/ADR-0013-beta.md"),
        ]
        plan = self._plan(tasks, policy=_policy(True, 2), repo=self.repo)
        self.assertEqual(len(plan.selected), 1)
        self.assertEqual(plan.groups, {})

    def test_editing_an_existing_adr_is_not_an_allocation(self) -> None:
        tasks = [
            _task("TASK-001", "docs/decisions/ADR-0007-existing.md"),
            _task("TASK-002", "src/x.py"),
        ]
        plan = self._plan(tasks, policy=_policy(True, 2), repo=self.repo)
        self.assertEqual(sorted(plan.selected), ["TASK-001", "TASK-002"])
        self.assertEqual(plan.groups["TARGET-001"]["sequence_allocations"], {})

    def test_a_reused_number_is_refused(self) -> None:
        sequence_allocator.reserve(
            self.workspace, lineage="TARGET-001", sequence="adr", task_id="TASK-001", number=13
        )
        with self.assertRaises(sequence_allocator.SequenceCollision):
            sequence_allocator.reserve(
                self.workspace, lineage="TARGET-001", sequence="adr", task_id="TASK-002", number=13
            )
        # Another lineage has its own numbering; the same task may re-reserve its own.
        sequence_allocator.reserve(
            self.workspace, lineage="TARGET-002", sequence="adr", task_id="TASK-002", number=13
        )
        sequence_allocator.reserve(
            self.workspace, lineage="TARGET-001", sequence="adr", task_id="TASK-001", number=13
        )

    def test_a_number_held_on_the_lineage_keeps_a_later_task_out_of_the_group(self) -> None:
        sequence_allocator.reserve(
            self.workspace, lineage="TARGET-001", sequence="adr", task_id="TASK-009", number=13
        )
        tasks = [_task("TASK-001", "src/x.py"), _task("TASK-002", "docs/decisions/ADR-0013-new.md")]
        plan = self._plan(tasks, policy=_policy(True, 2), repo=self.repo)
        self.assertEqual(len(plan.selected), 1)

    def test_allocation_is_idempotent_and_above_every_holder(self) -> None:
        first = sequence_allocator.allocate(
            self.workspace, lineage="T", sequence="adr", task_id="A", existing={7, 12}
        )
        again = sequence_allocator.allocate(
            self.workspace, lineage="T", sequence="adr", task_id="A", existing={7, 12}
        )
        second = sequence_allocator.allocate(
            self.workspace, lineage="T", sequence="adr", task_id="B", existing={7, 12}
        )
        self.assertEqual((first["number"], again["number"], second["number"]), (13, 13, 14))


def _fan_in_commands(task_id: str) -> list[str]:
    """TASK-001's validation fails on the combined head; the others add none."""
    return ["false"] if task_id == "TASK-001" else []


class MaximumConcurrencyTests(_Planner):
    """PEC-CONCURRENCY-ON (operator directive "PEC Maximum Velocity", 2026-12-08).

    The SHIPPED policy and the REAL budget (no patched budget) must admit eight
    independent mutating tasks at once and actually run them simultaneously, while
    overlapping or unproven scopes keep the exclusive lineage, the combined-head
    barrier still holds every parallel batch, and nothing leaks across campaigns or
    repositories.
    """

    files = [f"docs/{n}.md" for n in range(1, 9)] + ["src/x.py", "src/y.py"]

    def _shipped(self) -> dict[str, Any]:
        return yaml.safe_load(POLICY.read_text(encoding="utf-8"))

    def _plan_shipped(
        self,
        tasks: list[dict[str, Any]],
        *,
        campaign: str = CAMPAIGN,
        workspace: Path | None = None,
        repo: Path | None = None,
    ):
        """The shipped policy through the runner's own budget: nothing is patched but
        the target's repository path."""
        with patch.object(self.mod, "_task_repository_path", return_value=repo or self.repo):
            return self.mod.plan_peer_task_batch(
                campaign, tasks, {}, workspace=workspace or self.workspace
            )

    def _eight(self) -> list[dict[str, Any]]:
        return [_task(f"TASK-00{n}", f"docs/{n}.md") for n in range(1, 9)]

    def test_shipped_policy_is_eight_by_eight_with_scope_disjoint_on(self) -> None:
        policy = self._shipped()
        self.assertEqual(
            policy["limits"],
            {
                "max_active_dispatches": 8,
                "max_mutating_dispatches": 8,
                "max_mutating_dispatches_per_target_lineage": 1,
            },
        )
        self.assertEqual(
            policy["scope_disjoint_mutation"], {"enabled": True, "max_concurrent_per_lineage": 8}
        )
        budget = self.mod._peer_concurrency_budget()
        self.assertEqual((budget.total_lanes, budget.mutation_lanes), (8, 8))
        self.assertEqual(self.mod.scope_disjoint_lineage_limit(), 8)

    def test_eight_disjoint_mutating_tasks_are_planned_in_one_batch(self) -> None:
        plan = self._plan_shipped(self._eight())
        self.assertEqual(sorted(plan.selected), [f"TASK-00{n}" for n in range(1, 9)])
        group = plan.groups["TARGET-001"]
        self.assertEqual(len(group["tasks"]), 8)
        proof = json.loads((self.workspace / group["citation"]["proof"]).read_text())
        self.assertTrue(proof["disjoint"])

    def test_eight_planned_tasks_execute_simultaneously(self) -> None:
        """A barrier of eight parties only opens when all eight run at the same time:
        a serial or partial dispatch breaks it (timeout) and fails the batch."""
        plan = self._plan_shipped(self._eight())
        gate = threading.Barrier(8, timeout=20)
        lock = threading.Lock()
        live: list[int] = [0, 0]  # [in flight now, peak]

        def _run(_workspace: Path, contract: dict[str, Any]) -> dict[str, Any]:
            with lock:
                live[0] += 1
                live[1] = max(live[1], live[0])
            try:
                gate.wait()
            finally:
                with lock:
                    live[0] -= 1
            return {"status": "PASS", "task": contract["task"]}

        units = [{"task_id": t, "grant": True, "contract": {"task": t}} for t in plan.selected]
        with (
            patch.object(self.mod, "_run_peer_execution", _run),
            patch.object(self.mod, "_peer_pipeline", lambda: None),
        ):
            outcomes, failures = self.mod._dispatch_peer_batch(self.workspace, units)
        self.assertEqual(failures, {})
        self.assertEqual(sorted(outcomes), sorted(plan.selected))
        self.assertEqual(live[1], 8)

    def test_overlapping_write_scopes_still_serialize(self) -> None:
        tasks = [
            _task("TASK-001", "src/**"),
            _task("TASK-002", "src/x.py"),
            _task("TASK-003", "docs/1.md"),
            _task("TASK-004", "docs/2.md"),
        ]
        plan = self._plan_shipped(tasks)
        self.assertFalse({"TASK-001", "TASK-002"} <= set(plan.selected))
        self.assertIn("TASK-003", plan.selected)
        self.assertIn("TASK-004", plan.selected)

    def test_unproven_scopes_fall_back_to_the_exclusive_lineage(self) -> None:
        _git(self.repo, "branch", "-D", f"campaign/{CAMPAIGN}")
        plan = self._plan_shipped(self._eight())
        self.assertEqual(len(plan.selected), 1)
        self.assertEqual(plan.groups, {})
        self.assertFalse((self.workspace / "receipts/scope-disjointness").exists())
        whole = self._plan_shipped([_task("TASK-001", "**"), _task("TASK-002", "docs/1.md")])
        self.assertEqual(len(whole.selected), 1)

    def test_combined_head_validation_still_holds_an_eight_task_batch(self) -> None:
        plan = self._plan_shipped(self._eight())
        units = [
            {"task_id": t, "contract": {"validation_commands": _fan_in_commands(t)}}
            for t in plan.selected
        ]
        self.mod.record_fan_in_barrier(self.workspace, plan, units)
        states = dict.fromkeys(plan.selected, "COMPLETED")
        states["TASK-008"] = "SUBMITTED"
        with patch.object(self.mod, "_task_repository_path", return_value=self.repo):
            waiting = self.mod.enforce_fan_in_barrier(self.workspace, CAMPAIGN, states)
            self.assertEqual(waiting, set(plan.selected))
            states["TASK-008"] = "COMPLETED"
            with self.assertRaises(self.mod.CampaignError) as raised:
                self.mod.enforce_fan_in_barrier(self.workspace, CAMPAIGN, states)
        self.assertEqual(raised.exception.error_code, "COMBINED_HEAD_VALIDATION_FAILED")

    def test_no_cross_campaign_leakage(self) -> None:
        """Another campaign has no campaign/<id> base here and its own workspace: it
        proves nothing against this campaign's branch and writes no receipt into it."""
        plan_a = self._plan_shipped(self._eight())
        other_ws = self.tmp / "workspace-b"
        other_ws.mkdir()
        plan_b = self._plan_shipped(self._eight(), campaign="other-campaign-v1", workspace=other_ws)
        self.assertEqual(len(plan_b.selected), 1)
        self.assertEqual(plan_b.groups, {})
        self.assertFalse((other_ws / "receipts/scope-disjointness").exists())
        proof = json.loads(
            (self.workspace / plan_a.groups["TARGET-001"]["citation"]["proof"]).read_text()
        )
        self.assertEqual(sorted(proof["expanded_files"]), sorted(plan_a.selected))

    def test_no_cross_repository_leakage(self) -> None:
        """Same paths in two target repositories: each group holds one target's tasks
        only, and scope locks of different targets never conflict or merge."""
        tasks = [_task(f"TASK-00{n}", f"docs/{n}.md") for n in range(1, 5)]
        tasks += [
            {**_task(f"TASK-01{n}", f"docs/{n}.md"), "target_id": "TARGET-002"} for n in range(1, 5)
        ]
        plan = self._plan_shipped(tasks)
        for target, group in plan.groups.items():
            owners = {t["target_id"] for t in tasks if t["id"] in group["tasks"]}
            self.assertEqual(owners, {target})
        self.assertFalse(
            locks_conflict(
                ResourceLock(key=scope_key("TARGET-001", "docs/1.md"), mode="write"),
                ResourceLock(key=scope_key("TARGET-002", "docs/1.md"), mode="write"),
            )
        )


if __name__ == "__main__":  # pragma: no cover
    unittest.main()
