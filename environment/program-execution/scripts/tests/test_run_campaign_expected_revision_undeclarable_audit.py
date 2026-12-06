"""Auditor test (scu-2026-12, PEC-9 / PR #1551 @714f64b0): an unreadable revision fails closed.

``expected_revision`` is either a commit id (start ``campaign/<id>`` there) or a
recognized unpinned sentinel (``UNKNOWN``, ``collect_at_admission``: start at the
remote default). Any other value -- a branch name, a tag, a typo of a commit id --
declares something the runner cannot honor. Silently starting at the remote
default for it is exactly the PEC-9 failure, so the source must be refused:
either at intake (``campaign_input.preflight``) or with a ``CampaignError`` when
the integration branch is armed.
"""

from __future__ import annotations

import importlib.util
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import yaml

HERE = Path(__file__).resolve().parent
PE_ROOT = HERE.parents[1]
TEMPLATE = PE_ROOT / "templates/campaign-source-v2/CAMPAIGN_SOURCE.yaml"
MEMORY = "Quantum-L9/l9-graphiti-memory"


def _load(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


fixtures = _load("run_campaign_fixtures_for_undeclarable_audit", HERE / "test_run_campaign.py")


class UndeclarableExpectedRevisionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.mod = _load("run_campaign_undeclarable_audit_under_test", fixtures.SCRIPT)
        cls.ci = _load("campaign_input_undeclarable_audit", PE_ROOT / "scripts/campaign_input.py")

    def _source(self, declared: str) -> dict:
        document = yaml.safe_load(TEMPLATE.read_text(encoding="utf-8"))
        document["metadata"]["intended_host"] = MEMORY
        document["program"]["target_repository_id"] = MEMORY
        target = document["targets"][0]
        target.update(repository_id=MEMORY, authority_owner=MEMORY, expected_revision=declared)
        return document

    def _refused_at_intake(self, document: dict, temp: Path) -> bool:
        path = temp / "CAMPAIGN_SOURCE.yaml"
        path.write_text(yaml.safe_dump(document, sort_keys=False), encoding="utf-8")
        found = self.ci.classify(path)
        if not found.supported:
            return True
        try:
            self.ci.preflight(found)
        except self.ci.CampaignInputRejected:
            return True
        return False

    def _assert_fails_closed(self, declared: str) -> None:
        document = self._source(declared)
        with tempfile.TemporaryDirectory() as raw:
            temp = Path(raw)
            if self._refused_at_intake(document, temp):
                return
            origin = temp / "origin"
            origin.mkdir()
            fixtures._git_init(origin)
            env = fixtures._isolated_git_env()
            clone = temp / "clone"
            subprocess.run(
                ["git", "clone", "-q", str(origin), str(clone)],
                check=True,
                capture_output=True,
                env=env,
            )
            with self.assertRaises(self.mod.CampaignError, msg=declared):
                self.mod.ensure_integration_branch(
                    clone,
                    "undeclarable",
                    expected_revision=self.mod.declared_expected_revision(document, MEMORY),
                )

    def test_a_branch_name_fails_closed(self) -> None:
        self._assert_fails_closed("main")

    def test_a_slashed_branch_name_fails_closed(self) -> None:
        self._assert_fails_closed("release/next")

    def test_a_mistyped_commit_id_fails_closed(self) -> None:
        self._assert_fails_closed("7e6568b2c77dd0c170902a052e655804200621az")


if __name__ == "__main__":
    unittest.main()
