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


def _git(*args: str, cwd: Path | None = None) -> str:
    completed = subprocess.run(
        ["git", "-c", "user.email=t@example.com", "-c", "user.name=t", *args],
        cwd=cwd,
        capture_output=True,
        text=True,
        check=True,
    )
    return completed.stdout


class RetryFromBaseTests(unittest.TestCase):
    """#1452: `run_campaign.py retry --campaign <cid> --from-base`."""

    CID = "retry-proof"

    @classmethod
    def setUpClass(cls) -> None:
        cls.mod = _load("pe_c_run_campaign_retry", SCRIPT)

    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        base = Path(self._tmp.name)
        self.root = base / "l9"
        self.origin = base / "origin.git"
        _git("init", "--bare", "-b", "main", str(self.origin))
        seed = base / "seed"
        _git("init", "-b", "main", str(seed))
        (seed / "README.md").write_text("base\n", encoding="utf-8")
        _git("add", "README.md", cwd=seed)
        _git("commit", "-m", "base", cwd=seed)
        _git("push", str(self.origin), "main", cwd=seed)
        self.checkout = self.root / "program-worktrees" / self.CID
        self.checkout.parent.mkdir(parents=True)
        _git("clone", str(self.origin), str(self.checkout))
        runtime = self.root / "programs" / self.CID / "runtime"
        runtime.mkdir(parents=True)
        (runtime / "LAUNCH.json").write_text(
            json.dumps({"campaign_id": self.CID, "target_worktree": str(self.checkout)}),
            encoding="utf-8",
        )
        (runtime / "state.sqlite").write_bytes(b"controller state")
        primed = self.root / "primed" / self.CID
        primed.mkdir(parents=True)
        (primed / "PREPARE_STATE.json").write_text("{}\n", encoding="utf-8")

    def _status(self, live: list[dict[str, Any]]) -> Any:
        def fake(workspace: Path, command: str, *rest: str) -> dict[str, Any]:
            self.assertEqual(command, "status")
            self.assertEqual(
                Path(workspace).resolve(), (self.root / "programs" / self.CID).resolve()
            )
            return {"live_execution_attempts": live, "tasks": []}

        return unittest.mock.patch.object(self.mod, "pec_cmd", side_effect=fake)

    def _untouched(self) -> None:
        for label in self.mod.RETRY_PARKED_TREES:
            self.assertTrue((self.root / label / self.CID).exists(), label)
        self.assertFalse((self.root / "parked").exists())

    def test_refuses_while_an_attempt_is_live(self) -> None:
        with self._status([{"task_id": "TASK-002", "attempt_id": "A"}]):
            with self.assertRaises(self.mod.CampaignError) as ctx:
                self.mod.retry_from_base(campaign_id=self.CID, root=self.root)
        self.assertEqual(ctx.exception.error_code, "RETRY_LIVE_ATTEMPTS")
        self.assertIn("TASK-002", str(ctx.exception))
        self._untouched()

    def test_refuses_when_the_campaign_branch_is_published(self) -> None:
        _git("push", "origin", f"main:refs/heads/campaign/{self.CID}", cwd=self.checkout)
        with self._status([]):
            with self.assertRaises(self.mod.CampaignError) as ctx:
                self.mod.retry_from_base(campaign_id=self.CID, root=self.root)
        self.assertEqual(ctx.exception.error_code, "RETRY_CAMPAIGN_PUBLISHED")
        self._untouched()

    def test_refuses_when_publication_cannot_be_determined(self) -> None:
        _git(
            "remote", "set-url", "origin", str(self.origin.parent / "absent.git"), cwd=self.checkout
        )
        with self._status([]):
            with self.assertRaises(self.mod.CampaignError) as ctx:
                self.mod.retry_from_base(campaign_id=self.CID, root=self.root)
        self.assertEqual(ctx.exception.error_code, "RETRY_BRANCH_STATE_UNKNOWN")
        self._untouched()

    def test_parks_every_tree_with_a_sha256_receipt(self) -> None:
        expected = {
            label: {
                path.relative_to(self.root / label / self.CID).as_posix(): hashlib.sha256(
                    path.read_bytes()
                ).hexdigest()
                for path in (self.root / label / self.CID).rglob("*")
                if path.is_file() and not path.is_symlink()
            }
            for label in self.mod.RETRY_PARKED_TREES
        }
        with self._status([]):
            result = self.mod.retry_from_base(campaign_id=self.CID, root=self.root)
        self.assertEqual(result["status"], "PARKED")
        parked = Path(result["parked_to"])
        self.assertEqual(parked.parent, self.root / "parked" / self.CID)
        for label in self.mod.RETRY_PARKED_TREES:
            self.assertFalse((self.root / label / self.CID).exists(), label)
            self.assertTrue((parked / label).is_dir(), label)
        receipt = json.loads((parked / "PARK_RECEIPT.json").read_text(encoding="utf-8"))
        self.assertEqual(receipt["schema"], self.mod.RETRY_PARK_RECEIPT_SCHEMA)
        self.assertTrue(receipt["complete"])
        self.assertEqual(receipt["receipt_sha256"], result["receipt_sha256"])
        body = {key: value for key, value in receipt.items() if key != "receipt_sha256"}
        self.assertEqual(
            receipt["receipt_sha256"],
            hashlib.sha256(json.dumps(body, sort_keys=True).encode("utf-8")).hexdigest(),
        )
        recorded = {item["label"]: item["files"] for item in receipt["parked"]}
        for label, files in expected.items():
            self.assertEqual(
                {rel: digest.removeprefix("sha256:") for rel, digest in recorded[label].items()},
                files,
                label,
            )

    def test_cli_entrypoint_parks_and_refuses_an_unknown_campaign(self) -> None:
        with self._status([]):
            code = self.mod.main(
                ["retry", "--campaign", self.CID, "--from-base", "--l9-root", str(self.root)]
            )
        self.assertEqual(code, 0)
        self.assertTrue((self.root / "parked" / self.CID).is_dir())
        code = self.mod.main(
            ["retry", "--campaign", "absent", "--from-base", "--l9-root", str(self.root)]
        )
        self.assertNotEqual(code, 0)


# Worker process identity (#2084): ``worker_process`` reads a worker's start
# time and parent from ``/proc`` on Linux and from ``ps`` where ``/proc`` is
# absent (macOS). A live process is identified, a missing or unreadable one
# yields None (so ``record_worker_process`` refuses rather than recording a
# guess), and a host with ``/proc`` never mixes in ``ps`` output.
WORKER_PROCESS = PE_ROOT / "integrations" / "autonomy-control-plane" / "worker_process.py"


def _load_worker_process() -> Any:
    return _load("pec_worker_process_identity", WORKER_PROCESS)


def _dead_pid() -> int:
    child = subprocess.Popen([sys.executable, "-c", "pass"])
    child.wait()
    return child.pid


class NoProcFallbackTests(unittest.TestCase):
    """The ``ps`` path, exercised by pointing ``/proc`` at a missing directory."""

    def setUp(self) -> None:
        self.mod = _load_worker_process()
        patcher = unittest.mock.patch.object(self.mod, "_PROC", Path("/nonexistent-l9-proc"))
        patcher.start()
        self.addCleanup(patcher.stop)

    def test_live_process_has_start_time_and_parent(self) -> None:
        start = self.mod.process_start(os.getpid())
        self.assertIsInstance(start, str)
        self.assertTrue(start)
        self.assertEqual(self.mod.parent_pid(os.getpid()), os.getppid())

    def test_start_time_is_stable_for_one_process(self) -> None:
        self.assertEqual(self.mod.process_start(os.getpid()), self.mod.process_start(os.getpid()))

    def test_exited_process_has_no_identity(self) -> None:
        pid = _dead_pid()
        self.assertIsNone(self.mod.process_start(pid))
        self.assertIsNone(self.mod.parent_pid(pid))

    def test_unavailable_ps_fails_closed(self) -> None:
        with unittest.mock.patch.object(
            self.mod.subprocess, "check_output", side_effect=OSError("no ps")
        ):
            self.assertIsNone(self.mod.process_start(os.getpid()))
            self.assertIsNone(self.mod.parent_pid(os.getpid()))

    def test_non_numeric_parent_is_rejected(self) -> None:
        with unittest.mock.patch.object(self.mod, "_ps_field", return_value="not-a-pid"):
            self.assertIsNone(self.mod.parent_pid(os.getpid()))

    def test_unidentifiable_worker_is_not_recorded(self) -> None:
        authority = {"workspace": "/unused", "task_id": "T", "attempt_number": 1}
        with unittest.mock.patch.object(self.mod, "_ps_field", return_value=None):
            with self.assertRaisesRegex(OSError, "WORKER_PROCESS_UNREADABLE"):
                self.mod.record_worker_process(authority, os.getpid())


@unittest.skipUnless(Path("/proc/self/stat").is_file(), "host has no /proc")
class ProcHostTests(unittest.TestCase):
    """Where ``/proc`` exists it is the only source; ``ps`` is never consulted."""

    def setUp(self) -> None:
        self.mod = _load_worker_process()

    def test_proc_identity_matches_kernel(self) -> None:
        with unittest.mock.patch.object(
            self.mod, "_ps_field", side_effect=AssertionError("ps consulted")
        ):
            self.assertEqual(self.mod.parent_pid(os.getpid()), os.getppid())
            self.assertTrue(self.mod.process_start(os.getpid()).isdigit())

    def test_exited_process_does_not_fall_back_to_ps(self) -> None:
        pid = _dead_pid()
        with unittest.mock.patch.object(
            self.mod, "_ps_field", side_effect=AssertionError("ps consulted")
        ):
            self.assertIsNone(self.mod.process_start(pid))
            self.assertIsNone(self.mod.parent_pid(pid))


if __name__ == "__main__":
    unittest.main()
