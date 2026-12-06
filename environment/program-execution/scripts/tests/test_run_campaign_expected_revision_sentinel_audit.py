"""Auditor test (scu-2026-12, PEC-9 / PR #1551): an unpinned expected_revision is not a revision.

The campaign-source.v2 template ships ``expected_revision: UNKNOWN`` and sources
on main also declare ``collect_at_admission``; ``compile_campaign_source`` treats
``""``/``UNKNOWN`` as unpinned. Such a campaign declares no revision to start
from, so ``campaign/<id>`` must still start from the remote default exactly as
before PEC-9, never fail with "does not hold that commit".
"""

from __future__ import annotations

import importlib.util
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent


def _load(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


fixtures = _load("run_campaign_fixtures_for_sentinel_audit", HERE / "test_run_campaign.py")


class UnpinnedExpectedRevisionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.mod = _load("run_campaign_sentinel_audit_under_test", fixtures.SCRIPT)

    def _assert_starts_at_remote_default(self, declared: str) -> None:
        repository = "Quantum-L9/l9-graphiti-memory"
        document = {"targets": [{"repository_id": repository, "expected_revision": declared}]}
        with tempfile.TemporaryDirectory() as raw:
            temp = Path(raw)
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
            head = subprocess.run(
                ["git", "-C", str(clone), "rev-parse", "HEAD"],
                check=True,
                capture_output=True,
                text=True,
                env=env,
            ).stdout.strip()
            branch = self.mod.ensure_integration_branch(
                clone,
                "sentinel",
                expected_revision=self.mod.declared_expected_revision(document, repository),
            )
            started = subprocess.run(
                ["git", "-C", str(clone), "rev-parse", branch],
                check=True,
                capture_output=True,
                text=True,
                env=env,
            ).stdout.strip()
            self.assertEqual(started, head)

    def test_template_unknown_starts_at_the_remote_default(self) -> None:
        self._assert_starts_at_remote_default("UNKNOWN")

    def test_collect_at_admission_starts_at_the_remote_default(self) -> None:
        self._assert_starts_at_remote_default("collect_at_admission")


if __name__ == "__main__":
    unittest.main()
