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


def _task(task_id: str, *paths: str, read_only: bool = False) -> dict[str, Any]:
    return {
        "id": task_id,
        "title": task_id,
        "target_id": "TARGET-001",
        "execution_kind": "read_only" if read_only else "repo_local",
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

    def test_group_is_capped_at_the_declared_limit(self) -> None:
        tasks = [_task(f"TASK-00{n}", f"docs/{n}.md") for n in range(1, 5)]
        plan = self._plan(tasks, policy=_policy(True, 3), repo=self.repo)
        self.assertEqual(len(plan.selected), 3)

    def test_default_behaves_exactly_as_today(self) -> None:
        tasks = [
            _task("TASK-001", "docs/a.md"),
            _task("TASK-002", "src/x.py"),
            _task("TASK-003", "docs/b.md", read_only=True),
        ]
        default = yaml.safe_load(POLICY.read_text(encoding="utf-8"))
        self.assertEqual(
            default["scope_disjoint_mutation"], {"enabled": False, "max_concurrent_per_lineage": 1}
        )
        plan = self._plan(tasks, policy=default, repo=self.repo)
        self.assertEqual(plan.selected, ["TASK-001"])
        self.assertEqual(plan.groups, {})
        # The opt-in declared but switched off is the default too.
        plan = self._plan(tasks, policy=_policy(False, 8), repo=self.repo)
        self.assertEqual(plan.selected, ["TASK-001"])
        # And no scope lock is ever declared under the default.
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


class CombinedHeadRevalidationTests(_Planner):
    def _unit(self, task_id: str, *commands: str) -> dict[str, Any]:
        return {"task_id": task_id, "contract": {"validation_commands": list(commands)}}

    def _revalidate(self, units: list[dict[str, Any]]) -> dict[str, Any]:
        with patch.object(self.mod, "_task_repository_path", return_value=self.repo):
            return self.mod.revalidate_combined_head(self.workspace, CAMPAIGN, "TARGET-001", units)

    def test_passing_combined_head_is_recorded(self) -> None:
        receipt = self._revalidate(
            [
                self._unit("TASK-001", "test -f docs/a.md"),
                self._unit("TASK-002", "test -f src/x.py"),
            ]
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
            self._revalidate(
                [self._unit("TASK-001", "test -f docs/a.md"), self._unit("TASK-002", "false")]
            )
        self.assertEqual(raised.exception.error_code, "COMBINED_HEAD_VALIDATION_FAILED")
        self.assertIn("next batch is blocked", str(raised.exception))
        self.assertNotIn("fan-in", _git(self.repo, "worktree", "list"))

    def test_missing_integration_branch_blocks_rather_than_skips(self) -> None:
        _git(self.repo, "branch", "-D", f"campaign/{CAMPAIGN}")
        with self.assertRaises(self.mod.CampaignError) as raised:
            self._revalidate([self._unit("TASK-001", "true")])
        self.assertEqual(raised.exception.error_code, "COMBINED_HEAD_UNVALIDATED")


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


if __name__ == "__main__":  # pragma: no cover
    unittest.main()
