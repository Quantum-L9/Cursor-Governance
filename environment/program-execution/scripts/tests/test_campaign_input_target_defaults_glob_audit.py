"""Auditor test (scu-2026-12, M-PEC10 / PR #1550): a glob writable scope is not an exemption.

A campaign-source.v2 task may declare a root-anchored glob as writable scope
(``src/pkg/**``; compile_campaign_source recommends it for a directory). Such a
task may write Python files, so the target's required lint validations are owed
for it just as for an exact ``.py`` path. Intake must not accept a task that can
write ``*.py`` under a registered target while declaring no ruff validation.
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
MEMORY = "Quantum-L9/l9-graphiti-memory"


def _load():
    spec = importlib.util.spec_from_file_location("campaign_input_glob_audit", SCRIPT)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def _memory_source(*, paths: list[str], validations: list[str]) -> dict:
    document = yaml.safe_load(TEMPLATE.read_text(encoding="utf-8"))
    document["metadata"]["intended_host"] = MEMORY
    document["program"]["target_repository_id"] = MEMORY
    target = document["targets"][0]
    target.update(repository_id=MEMORY, authority_owner=MEMORY)
    task = document["tasks"][0]
    task["paths"] = paths
    task["validation"] = [
        {
            "id": f"VAL-{index:03d}",
            "method": "command",
            "command_or_inspection": command,
            "environment": "repo_local",
            "expected_result": "PASS",
        }
        for index, command in enumerate(validations, 1)
    ]
    return document


class GlobScopeIsNotAnExemptionTests(unittest.TestCase):
    def setUp(self) -> None:
        self.ci = _load()
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)

    def _preflight(self, document: dict) -> None:
        path = Path(self.tmp.name) / "CAMPAIGN_SOURCE.yaml"
        path.write_text(yaml.safe_dump(document, sort_keys=False), encoding="utf-8")
        found = self.ci.classify(path)
        self.assertTrue(found.supported, found)
        self.ci.preflight(found)

    def test_a_directory_glob_scope_without_the_lint_gate_is_refused(self) -> None:
        document = _memory_source(
            paths=["src/l9_graphite_memory/**"],
            validations=["python -m pytest -q tests/unit"],
        )
        with self.assertRaises(self.ci.CampaignInputRejected) as caught:
            self._preflight(document)
        self.assertIn("TARGET_VALIDATION_DEFAULTS", caught.exception.reason)


if __name__ == "__main__":
    unittest.main()
