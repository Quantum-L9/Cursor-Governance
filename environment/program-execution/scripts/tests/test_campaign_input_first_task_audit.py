"""Independent audit of lane PEC-6 (Quantum-L9/Cursor-Governance#1545).

The new front-door rule claims to refuse only a campaign source "the runner cannot arm". The
runner does not read the source's list order: ``run_campaign.locked_tasks`` sorts the program
lock's tasks by id (``tasks.sort(key=lambda item: str(item["id"]))``) before checking that the
first is ``FIRST_TASK_ID``. And ``compile_campaign_source`` treats ``dependency_edges`` as the only
ordering authority. A source that lists ``TASK-002`` before ``TASK-001`` is therefore armable,
yet at 72171bf4 ``preflight`` refuses it because ``tasks[0]`` is not ``TASK-001``. Without the
new rule the same source passes preflight. The PR's ``test_the_first_task_must_be_listed_first``
encodes that list-order contract, which the runner does not have.
"""

from __future__ import annotations

import importlib.util
import sys
import tempfile
import unittest
from pathlib import Path

import yaml

PE_ROOT = Path(__file__).resolve().parents[2]
SCRIPT = PE_ROOT / "scripts/campaign_input.py"
TEMPLATE = PE_ROOT / "templates/campaign-source-v2/CAMPAIGN_SOURCE.yaml"


def _load():
    spec = importlib.util.spec_from_file_location("campaign_input_first_task_audit", SCRIPT)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


class AuditFirstTaskOrder(unittest.TestCase):
    def test_audit_an_armable_source_listed_out_of_order_is_not_refused(self) -> None:
        ci = _load()
        document = yaml.safe_load(TEMPLATE.read_text(encoding="utf-8"))
        first = document["tasks"][0]
        assert first["id"] == "TASK-001"
        second = {**first, "id": "TASK-002", "completion_gate_ids": first["completion_gate_ids"]}
        document["tasks"] = [second, first]
        document["waves"][0]["task_ids"] = ["TASK-002", "TASK-001"]
        document["gates"][0]["task_ids"] = ["TASK-002", "TASK-001"]
        with tempfile.TemporaryDirectory() as raw:
            path = Path(raw) / "CAMPAIGN_SOURCE.yaml"
            path.write_text(yaml.safe_dump(document, sort_keys=False), encoding="utf-8")
            found = ci.classify(path)
            self.assertTrue(found.supported)
            # The runner sorts the lock by id, so TASK-001 is armed first; nothing to refuse.
            ci.preflight(found)


if __name__ == "__main__":
    unittest.main()
