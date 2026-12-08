"""Lane PE-C (campaign ci-core-analyze-01): retry evidence, resume shape, retry-from-base.

* #1393 -- a plain (non ``--fast``) prepare records the compiled source shape,
  so the next ``make campaign`` resumes instead of stopping at
  RESUME_SOURCE_UNVERIFIED.
* #1451 -- a retry's Rendered Contract and Worker Brief carry the prior
  attempt's failing verification evidence.
* #1452 -- ``run_campaign.py retry --campaign <cid> --from-base`` parks the
  prior runtime state under ``$L9_ROOT/parked/<cid>/<utc>/`` with a sha256
  receipt, and refuses while attempts are live or the campaign branch is
  published.
"""

from __future__ import annotations

import hashlib
import importlib.util
import json
import os
import subprocess
import sys
import tempfile
import unittest
import unittest.mock
from pathlib import Path
from typing import Any

PE_ROOT = Path(__file__).resolve().parents[2]
SCRIPT = PE_ROOT / "scripts/run_campaign.py"
SUITE = Path(__file__).resolve().parent / "test_run_campaign.py"


def _load(name: str, path: Path) -> Any:
    spec = importlib.util.spec_from_file_location(name, path)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"cannot load {path}")
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


#: The runner suite owns the host-repository fixture and the injected stack /
#: projection verdicts; reuse them rather than restating them here.
suite = _load("pe_c_run_campaign_suite", SUITE)


class PlainPrepareRecordsSourceShapeTests(unittest.TestCase):
    """#1393: the compile stage's source shape survives a plain prepare."""

    @classmethod
    def setUpClass(cls) -> None:
        cls.mod = _load("pe_c_run_campaign_shape", SCRIPT)
        cls.activate = _load("pe_c_compile_activation", suite.ACTIVATE)

    def _prepare(self, root: Path, l9: Path, *, fast: bool) -> str:
        source = self.activate.build_source(suite.READY_SEED, stamp="2026-01-01T00:00:00Z")
        path = root / "CAMPAIGN_SOURCE.yaml"
        suite._dump(path, source)
        with unittest.mock.patch.dict(os.environ, {self.mod.PE_MODE_ENV: ""}, clear=False):
            report = self.mod.run_campaign(
                path,
                until="blueprint",
                primary=root.parent / "primary",
                repo_root=root,
                l9_root=l9,
                fast=fast,
                hooks=self.mod.Hooks(
                    context7_stack=suite._stack_ok,
                    bind_projection=suite._projection_ok,
                    compile_source=lambda _source, target: Path(target).mkdir(
                        parents=True, exist_ok=True
                    ),
                    validate_blueprint=lambda _target: [],
                ),
            )
        return report.campaign_id

    def _arm(self, l9: Path, root: Path, campaign_id: str) -> Path:
        """Stand in for bootstrap: the live runtime a first launch leaves."""
        workspace = l9 / "programs" / campaign_id
        runtime = workspace / "runtime"
        runtime.mkdir(parents=True, exist_ok=True)
        (runtime / "program-lock.json").write_text("{}\n", encoding="utf-8")
        (runtime / "LAUNCH.json").write_text(
            json.dumps(
                {
                    "runtime_status": "active",
                    "host_lifecycle": "in_progress",
                    "campaign_id": campaign_id,
                    "host_worktree": str(root),
                }
            ),
            encoding="utf-8",
        )
        return workspace

    def test_plain_prepare_then_resume_is_not_unverified(self) -> None:
        with tempfile.TemporaryDirectory() as raw:
            root = suite._host_repo(Path(raw) / "host")
            l9 = Path(raw) / "l9"
            campaign_id = self._prepare(root, l9, fast=False)
            workspace = self._arm(l9, root, campaign_id)
            verdict = self.mod.reconcile_resumed_source(
                campaign_id=campaign_id,
                source=self.mod.campaign_source_path(root, campaign_id),
                pec_workspace=workspace,
                l9_home=l9,
                repo_root=root,
            )
            self.assertEqual(verdict, {"status": "CURRENT"})

    def test_plain_prepare_still_catches_a_program_body_edit(self) -> None:
        """Recording the shape must not turn drift detection off."""
        with tempfile.TemporaryDirectory() as raw:
            root = suite._host_repo(Path(raw) / "host")
            l9 = Path(raw) / "l9"
            campaign_id = self._prepare(root, l9, fast=False)
            workspace = self._arm(l9, root, campaign_id)
            source = self.mod.campaign_source_path(root, campaign_id)
            import yaml

            document = yaml.safe_load(source.read_text(encoding="utf-8"))
            document["tasks"].append(dict(document["tasks"][-1], id="TASK-099"))
            source.write_text(yaml.safe_dump(document, sort_keys=False), encoding="utf-8")
            with self.assertRaises(self.mod.CampaignError) as ctx:
                self.mod.reconcile_resumed_source(
                    campaign_id=campaign_id,
                    source=source,
                    pec_workspace=workspace,
                    l9_home=l9,
                    repo_root=root,
                )
            self.assertEqual(ctx.exception.error_code, "SOURCE_DRIFT_ON_RESUME")


class HookWorkerBriefCarriesPriorEvidenceTests(unittest.TestCase):
    """#1451: the hook-owned worker brief renders the contract's prior evidence."""

    @classmethod
    def setUpClass(cls) -> None:
        cls.worker = _load("pe_c_pe_worker", PE_ROOT / "scripts/pe_worker.py")

    TASK = {"id": "TASK-001", "title": "t", "objective": "o"}
    BASE = {"base_sha": "0" * 40, "writable_paths": ["a.md"], "validation_commands": ["make t"]}

    def test_first_attempt_brief_is_unchanged(self) -> None:
        brief = self.worker.render_worker_brief(self.TASK, dict(self.BASE), Path("/wt"))
        self.assertNotIn("Prior attempt evidence", brief)

    def test_retry_brief_names_the_failing_validation(self) -> None:
        contract = dict(
            self.BASE,
            prior_attempt_evidence={
                "status": "AVAILABLE",
                "attempt_number": 1,
                "verdict": "FAILED",
                "evidence_id": "EVID-RUNTIME-TASK-001-001",
                "receipt_digest": "abc123",
                "failing_gates": {"validation": "FAIL"},
                "failing_validations": [
                    {
                        "command": "make t",
                        "status": "FAIL",
                        "exit_code": 1,
                        "stdout_tail": "",
                        "stderr_tail": "AssertionError: boom",
                    }
                ],
            },
        )
        brief = self.worker.render_worker_brief(self.TASK, contract, Path("/wt"))
        self.assertIn("## Prior attempt evidence (this is a retry)", brief)
        self.assertIn("verdict FAILED", brief)
        self.assertIn("`make t`: FAIL (exit 1)", brief)
        self.assertIn("AssertionError: boom", brief)

    def test_retry_brief_says_when_evidence_is_unavailable(self) -> None:
        contract = dict(
            self.BASE, prior_attempt_evidence={"status": "UNAVAILABLE", "reason": "none"}
        )
        brief = self.worker.render_worker_brief(self.TASK, contract, Path("/wt"))
        self.assertIn("- UNAVAILABLE: none", brief)


if __name__ == "__main__":
    unittest.main()
