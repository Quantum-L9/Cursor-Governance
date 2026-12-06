"""Auditor test (scu-2026-12, PEC-9, PR #1551 @b1521a11): refuse it at intake.

``run_campaign.declared_expected_revision`` refuses an ``expected_revision`` that
is neither a commit id nor a sentinel, but it is called from ``_stage_runtime``
(arm), after ``_stage_isolate_and_emit`` has already created the isolated
worktree. The lane requires the refusal before any worktree is created, and the
campaign-source.v2 intake (``campaign_input.preflight``, run by
``_stage_classify_and_prime`` before isolation and by ``--check-input``) is
where a deterministic source defect is decided. A sentinel stays accepted.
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
    spec = importlib.util.spec_from_file_location("campaign_input_revision_intake_audit", SCRIPT)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


class ExpectedRevisionIntakeTests(unittest.TestCase):
    def setUp(self) -> None:
        self.ci = _load()
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)

    def _preflight(self, declared: str) -> None:
        document = yaml.safe_load(TEMPLATE.read_text(encoding="utf-8"))
        document["metadata"]["intended_host"] = MEMORY
        document["program"]["target_repository_id"] = MEMORY
        target = document["targets"][0]
        target.update(repository_id=MEMORY, authority_owner=MEMORY, expected_revision=declared)
        path = Path(self.tmp.name) / "CAMPAIGN_SOURCE.yaml"
        path.write_text(yaml.safe_dump(document, sort_keys=False), encoding="utf-8")
        found = self.ci.classify(path)
        self.assertTrue(found.supported, found)
        self.ci.preflight(found)

    def test_a_branch_name_is_refused_at_intake(self) -> None:
        for declared in ("main", "HEAD", "release/next"):
            with self.subTest(declared=declared):
                with self.assertRaises(self.ci.CampaignInputRejected) as caught:
                    self._preflight(declared)
                self.assertIn("expected_revision", caught.exception.reason)

    def test_a_sentinel_is_accepted_at_intake(self) -> None:
        for declared in (
            "UNKNOWN",
            "collect_at_admission",
            "7e6568b2c77dd0c170902a052e655804200621a3",
        ):
            with self.subTest(declared=declared):
                try:
                    self._preflight(declared)
                except self.ci.CampaignInputRejected as exc:  # pragma: no cover - failure detail
                    self.assertNotIn("expected_revision", exc.reason)


if __name__ == "__main__":
    unittest.main()
