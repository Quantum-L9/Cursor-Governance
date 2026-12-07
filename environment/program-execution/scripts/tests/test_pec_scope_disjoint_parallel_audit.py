"""Auditor tests for lane P1-D (written by the campaign auditor; builders never edit this file).

Spec: docs/campaigns/pec-hardening-2026-12/lanes/P1-D.md. "Fan-in: after each batch's
cherry-picks, the campaign-level validation re-runs on the combined head before the next batch
is claimed. A failure blocks the next batch." The lane decision defines that validation as the
union of the shared batch's declared `validation_commands`, which may be empty. A combined head
on which nothing re-ran has not been validated, so it must not be recorded as PASS, and the
barrier must not release the next batch on it (validation-and-correctness: empty discovery is
not PASS unless the contract establishes that empty is valid).
"""

from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path
from typing import Any
from unittest.mock import patch

PE_ROOT = Path(__file__).resolve().parents[2]
if str(PE_ROOT) not in sys.path:
    sys.path.append(str(PE_ROOT))


def _load(name: str, path: Path) -> Any:
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


_builder = _load(
    "p1d_scope_disjoint_audit_fixtures",
    Path(__file__).with_name("test_pec_scope_disjoint_parallel.py"),
)
CAMPAIGN = _builder.CAMPAIGN
_entry = _builder._entry


class CombinedHeadWithNothingToRunAuditTests(_builder._Planner):
    def _revalidate(self, entry: dict[str, Any]) -> dict[str, Any]:
        with patch.object(self.mod, "_task_repository_path", return_value=self.repo):
            return self.mod.revalidate_combined_head(self.workspace, CAMPAIGN, entry)

    def test_a_combined_head_on_which_nothing_ran_is_not_recorded_as_pass(self) -> None:
        with self.assertRaises(self.mod.CampaignError):
            self._revalidate(_entry([]))
        receipts = sorted((self.workspace / "receipts" / "fan-in").glob("*.json"))
        for path in receipts:
            self.assertNotEqual(json.loads(path.read_text())["status"], "PASS", path)

    def test_the_barrier_does_not_release_a_batch_nobody_validated(self) -> None:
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
            {"task_id": "TASK-001", "contract": {"validation_commands": []}},
            {"task_id": "TASK-002", "contract": {"validation_commands": []}},
        ]
        self.mod.record_fan_in_barrier(self.workspace, plan, units)
        done = {"TASK-001": "COMPLETED", "TASK-002": "COMPLETED"}
        with patch.object(self.mod, "_task_repository_path", return_value=self.repo):
            with self.assertRaises(self.mod.CampaignError):
                self.mod.enforce_fan_in_barrier(self.workspace, CAMPAIGN, done)
        barrier = json.loads((self.workspace / "runtime/fan-in-barrier.json").read_text())
        self.assertNotEqual(barrier["entries"][0]["status"], "passed")

    def test_a_batch_with_commands_still_passes(self) -> None:
        """The other direction: a real validation that passes still releases the batch."""
        receipt = self._revalidate(_entry([("TASK-001", "test -f docs/a.md")]))
        self.assertEqual(receipt["status"], "PASS")
