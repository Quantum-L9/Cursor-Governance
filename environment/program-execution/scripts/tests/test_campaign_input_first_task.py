"""The front door refuses a campaign source the runner cannot arm.

run_campaign arms FIRST_TASK_ID first and refuses a program lock that does not
start with it. A campaign-source.v2 numbered from TASK-201 classified as
SUPPORTED, then compiled, admitted and bootstrapped a PEC container before it
failed with "program lock is missing TASK-001" (scu-2026-12 lane M, PEC-6).
That is a deterministic source defect, so preflight decides it, before
anything is created.
"""

from __future__ import annotations

import importlib.util
import re
import sys
import tempfile
import unittest
from pathlib import Path

import yaml

PE_ROOT = Path(__file__).resolve().parents[2]
SCRIPT = PE_ROOT / "scripts/campaign_input.py"
RUNNER = PE_ROOT / "scripts/run_campaign.py"
TEMPLATE = PE_ROOT / "templates/campaign-source-v2/CAMPAIGN_SOURCE.yaml"


def _load():
    spec = importlib.util.spec_from_file_location("campaign_input_first_task", SCRIPT)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


class FirstTaskTests(unittest.TestCase):
    def setUp(self) -> None:
        self.ci = _load()
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)

    def _source(self, text: str) -> Path:
        path = Path(self.tmp.name) / "CAMPAIGN_SOURCE.yaml"
        path.write_text(text, encoding="utf-8")
        return path

    def test_the_front_door_names_the_task_the_runner_arms_first(self) -> None:
        runner = RUNNER.read_text(encoding="utf-8")
        match = re.search(r'^FIRST_TASK_ID = "([^"]+)"$', runner, re.MULTILINE)
        assert match, "run_campaign.FIRST_TASK_ID not found"
        self.assertEqual(self.ci.FIRST_TASK_ID, match.group(1))

    def test_a_source_that_starts_with_the_first_task_passes(self) -> None:
        found = self.ci.classify(self._source(TEMPLATE.read_text(encoding="utf-8")))
        self.assertTrue(found.supported)
        self.ci.preflight(found)

    def test_a_source_without_the_first_task_is_refused_before_anything_runs(self) -> None:
        text = TEMPLATE.read_text(encoding="utf-8").replace("TASK-001", "TASK-201")
        found = self.ci.classify(self._source(text))
        self.assertTrue(found.supported)
        with self.assertRaises(self.ci.CampaignInputRejected) as caught:
            self.ci.preflight(found)
        self.assertIn("TASK-001", caught.exception.reason)
        self.assertIn("TASK-201", caught.exception.reason)

    def test_a_lower_id_than_the_first_task_is_refused(self) -> None:
        """The runner sorts the lock by id, so a TASK-000 would be armed before TASK-001."""
        document = yaml.safe_load(TEMPLATE.read_text(encoding="utf-8"))
        first = document["tasks"][0]
        lower = {**first, "id": "TASK-000", "completion_gate_ids": first["completion_gate_ids"]}
        document["tasks"] = [first, lower]
        document["waves"][0]["task_ids"] = ["TASK-001", "TASK-000"]
        document["gates"][0]["task_ids"] = ["TASK-001", "TASK-000"]
        found = self.ci.classify(self._source(yaml.safe_dump(document, sort_keys=False)))
        with self.assertRaises(self.ci.CampaignInputRejected) as caught:
            self.ci.preflight(found)
        self.assertIn("TASK-001", caught.exception.reason)
        self.assertIn("TASK-000", caught.exception.reason)


if __name__ == "__main__":
    unittest.main()
