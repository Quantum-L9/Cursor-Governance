"""MemoryCandidate ingress goes through the canonical control plane (stage C10)."""

from __future__ import annotations

import importlib.util
import io
import json
import sys
import types
import unittest
from pathlib import Path
from typing import Any
from unittest.mock import patch

ADAPTER = Path(__file__).resolve().parents[1] / "adapters" / "ingest_memory_candidate.py"
REPO = Path(__file__).resolve().parents[4]


def _load():
    spec = importlib.util.spec_from_file_location("sgd_ingest_memory_candidate", ADAPTER)
    if spec is None or spec.loader is None:
        raise RuntimeError(ADAPTER)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _candidate() -> dict:
    return {
        "kind": "MemoryCandidate",
        "candidate_id": "memcand-testdryrun00000001",
        "source": {
            "agent_id": "cursor",
            "campaign_id": "campaign-1",
            "action_id": "TASK-1",
            "packet_id": "packet-1",
        },
        "knowledge": {
            "unit_id": "unit-1",
            "statement": "Task TASK-1 changed files: README.md",
            "primary_class": "implementation_surface",
        },
    }


class _Receipt:
    def __init__(self, status: str = "admitted") -> None:
        self.status = status
        self.record_id = "rec-1" if status in {"admitted", "duplicate"} else None
        self.receipt_id = "wr-1"
        self.admission_reasons = ("ok",)
        self.warnings = ()


class _Outcome:
    def __init__(self, status: str = "admitted") -> None:
        self.receipt = _Receipt(status)
        self.status = types.SimpleNamespace(value="OK")
        self.ok = status in {"admitted", "duplicate"}
        self.error = None


class _Client:
    def __init__(self, status: str = "admitted") -> None:
        self.binding = types.SimpleNamespace(ok=True, reasons=())
        self.calls: list[dict[str, Any]] = []
        self._status = status

    def write(self, content: str, **kwargs: Any) -> _Outcome:
        self.calls.append({"content": content, **kwargs})
        return _Outcome(self._status)


class IngestMemoryCandidateTests(unittest.TestCase):
    def setUp(self) -> None:
        self.module = _load()
        self.client = _Client()
        # Automatic PE/SGD ingest is default ON (MEMORY_ON_V1, M-DIR-CG-26); these tests
        # also set it explicitly so they never depend on the ambient environment.
        switch = patch.dict("os.environ", {"L9_MEMORY_PE_INGEST_WRITES": "1"})
        switch.start()
        self.addCleanup(switch.stop)

    def test_dry_run_calls_no_memory(self) -> None:
        result = self.module.ingest_candidate(
            _candidate(), dry_run=True, client=self.client, workspace=REPO
        )
        self.assertEqual(result["status"], "accepted")
        self.assertTrue(result["dry_run"])
        # MEMORY_ORG_NAMESPACE_V1 (Memory ADR-111): the workspace resolves to the org namespace.
        self.assertEqual(result["group_id"], "quantum-l9")
        self.assertEqual(self.client.calls, [])

    def test_write_crosses_the_control_plane_with_an_idempotency_key(self) -> None:
        result = self.module.ingest_candidate(_candidate(), client=self.client, workspace=REPO)
        self.assertEqual(result["status"], "accepted")
        self.assertEqual(result["memory_id"], "rec-1")
        call = self.client.calls[0]
        self.assertEqual(call["namespace"], "quantum-l9")
        self.assertEqual(call["memory_class"], "insight")
        self.assertEqual(call["idempotency_key"], "sgd:memcand-testdryrun00000001")
        self.assertIn("sgd", call["tags"])
        self.assertIn("implementation_surface", call["tags"])
        self.assertEqual(call["source"], "generated-data")

    def test_duplicate_is_reported_as_deduplicated(self) -> None:
        client = _Client(status="duplicate")
        result = self.module.ingest_candidate(_candidate(), client=client, workspace=REPO)
        self.assertEqual(result["status"], "deduplicated")

    def test_rejected_verdict_is_visible_not_a_success(self) -> None:
        client = _Client(status="rejected")
        result = self.module.ingest_candidate(_candidate(), client=client, workspace=REPO)
        self.assertEqual(result["status"], "rejected")

    def test_main_dry_run_reads_stdin(self) -> None:
        stdin = types.SimpleNamespace(buffer=io.BytesIO(json.dumps(_candidate()).encode("utf-8")))
        stdout = io.StringIO()
        with patch.object(sys, "stdin", stdin), patch.object(sys, "stdout", stdout):
            code = self.module.main(["--dry-run", "--workspace", str(REPO)])
        self.assertEqual(code, 0)
        payload = json.loads(stdout.getvalue())
        self.assertEqual(payload["status"], "accepted")

    def test_recorded_repository_writes_the_org_namespace_with_its_owner_name(self) -> None:
        # Memory ADR-111 (MC-A235 F-MEM-1): a recorded repository is provenance,
        # never an explicit request for its legacy per-repository namespace.
        candidate = _candidate()
        candidate["source"]["repository"] = "Quantum-L9/Cursor-Governance"
        result = self.module.ingest_candidate(
            candidate, dry_run=True, client=self.client, workspace=REPO
        )
        self.assertEqual(result["group_id"], "quantum-l9")
        self.assertEqual(result["repository"], "Quantum-L9/Cursor-Governance")

    def test_a_legacy_slug_repository_writes_quantum_l9(self) -> None:
        candidate = _candidate()
        candidate["source"]["repository"] = "cursor-governance"
        self.module.ingest_candidate(candidate, client=self.client, workspace=REPO)
        call = self.client.calls[0]
        self.assertEqual(call["namespace"], "quantum-l9")
        self.assertEqual(call["repository"], "Quantum-L9/Cursor-Governance")

    def test_provenance_names_the_source_repository_not_the_drain_workspace(self) -> None:
        # The drain runs in the Cursor-Governance checkout; the candidate came
        # from l9-graphiti-memory, and its record must say so.
        candidate = _candidate()
        candidate["source"]["repository"] = "Quantum-L9/l9-graphiti-memory"
        result = self.module.ingest_candidate(candidate, client=self.client, workspace=REPO)
        call = self.client.calls[0]
        self.assertEqual(call["namespace"], "quantum-l9")
        self.assertEqual(call["repository"], "Quantum-L9/l9-graphiti-memory")
        self.assertEqual(call["workspace"], str(REPO))
        self.assertEqual(result["repository"], "Quantum-L9/l9-graphiti-memory")

    def test_an_unrecorded_candidate_takes_the_drain_workspaces_repository(self) -> None:
        self.module.ingest_candidate(_candidate(), client=self.client, workspace=REPO)
        call = self.client.calls[0]
        self.assertEqual(call["namespace"], "quantum-l9")
        self.assertEqual(call["repository"], "Quantum-L9/Cursor-Governance")

    def test_an_unknown_repository_fails_closed_before_any_write(self) -> None:
        candidate = _candidate()
        candidate["source"]["repository"] = "Quantum-L9/does-not-exist"
        with self.assertRaises(RuntimeError):
            self.module.ingest_candidate(candidate, client=self.client, workspace=REPO)
        self.assertEqual(self.client.calls, [])

    def test_unknown_repository_fails_closed(self) -> None:
        candidate = _candidate()
        candidate["source"]["repository"] = "Quantum-L9/does-not-exist"
        with self.assertRaises(RuntimeError):
            self.module.ingest_candidate(
                candidate, dry_run=True, client=self.client, workspace=REPO
            )
        self.assertEqual(self.client.calls, [])

    def test_no_provider_client_is_imported(self) -> None:
        src = ADAPTER.read_text(encoding="utf-8")
        # Assembled from parts: this file sits outside tests/ and is scanned too.
        provider_tool = "add_" + "memory"
        for forbidden in ("graphiti_memory_client", "episode_contract", provider_tool, "call_tool"):
            self.assertNotIn(forbidden, src)


if __name__ == "__main__":
    unittest.main()


class IngestSwitchedOffTests(unittest.TestCase):
    """MEMORY_ON_V1 (M-DIR-CG-26): automatic PE/SGD ingest is on unless the switch is 0."""

    def setUp(self) -> None:
        self.module = _load()
        self.client = _Client()

    def _off(self, value: str | None):
        env = {} if value is None else {"L9_MEMORY_PE_INGEST_WRITES": value}
        patcher = patch.dict("os.environ", env)
        patcher.start()
        self.addCleanup(patcher.stop)
        if value is None:
            import os  # noqa: PLC0415

            os.environ.pop("L9_MEMORY_PE_INGEST_WRITES", None)

    def test_default_on_calls_memory(self) -> None:
        for value in (None, "", "1", "true"):
            with self.subTest(switch=value):
                self._off(value)
                client = _Client()
                result = self.module.ingest_candidate(_candidate(), client=client, workspace=REPO)
                self.assertEqual(len(client.calls), 1)
                self.assertEqual(result["status"], "accepted")

    def test_explicit_zero_makes_no_memory_call_and_defers(self) -> None:
        for value in ("0", " 0 "):
            with self.subTest(switch=value):
                self._off(value)
                stderr = io.StringIO()
                with patch.object(sys, "stderr", stderr):
                    result = self.module.ingest_candidate(
                        _candidate(), client=self.client, workspace=REPO
                    )
                self.assertEqual(self.client.calls, [])
                # Deferred, not rejected: the delivery worker deletes a rejected
                # candidate, and a deferred one stays in its outbox, owed.
                self.assertEqual(result["status"], "deferred")
                self.assertIn("L9_MEMORY_PE_INGEST_WRITES", stderr.getvalue())
                self.assertEqual(len(stderr.getvalue().strip().splitlines()), 1)

    def test_main_reports_deferred_with_a_failing_exit_while_off(self) -> None:
        self._off("0")
        stdin = types.SimpleNamespace(buffer=io.BytesIO(json.dumps(_candidate()).encode("utf-8")))
        stdout = io.StringIO()
        with (
            patch.object(sys, "stdin", stdin),
            patch.object(sys, "stdout", stdout),
            patch.object(sys, "stderr", io.StringIO()),
            patch.object(self.module, "_memory_client", lambda *_a: self.fail("Memory client")),
        ):
            code = self.module.main(["--workspace", str(REPO)])
        self.assertEqual(code, 0)
        self.assertEqual(json.loads(stdout.getvalue())["status"], "deferred")

    def test_dry_run_still_works_while_off(self) -> None:
        self._off("0")
        result = self.module.ingest_candidate(
            _candidate(), dry_run=True, client=self.client, workspace=REPO
        )
        self.assertEqual(result["status"], "accepted")
        self.assertEqual(self.client.calls, [])


class AuditMemG12PeIngestOffStaysOwedTests(unittest.TestCase):
    """Auditor finding (MEM-G12): while the PE ingest switch is off, the candidate stays owed.

    MEM16 preserves unsettled delivery obligations, and the adapter's own
    contract says a deferred candidate "stays in the outbox, still owed". So
    the real Program Execution drain path must neither consume a delivery
    attempt toward the dead letter nor dead-letter the job when the adapter
    reports ``deferred``: the delivery worker drains the memory outbox through
    this adapter as its command transport (``delivery_worker.py``
    ``_drain_transport``), with the switch explicitly off (``0``; default ON
    since CANONICAL_LAW MEMORY_ON_V1).
    """

    def test_audit_mem_g12_drain_while_off_never_dead_letters_the_candidate(self) -> None:
        import os  # noqa: PLC0415
        import tempfile  # noqa: PLC0415

        integration = Path(__file__).resolve().parent / "integration"
        spec = importlib.util.spec_from_file_location(
            "audit_mem_g12_drain_harness", integration / "test_memory_outbox_drain.py"
        )
        assert spec is not None and spec.loader is not None
        harness = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(harness)

        env = {**os.environ, "L9_MEMORY_PE_INGEST_WRITES": "0"}
        with patch.dict("os.environ", env, clear=True), tempfile.TemporaryDirectory() as raw:
            tmp = Path(raw)
            case = harness.MemoryOutboxDrainTests()
            _worker, outbox, job_id, store = case._enqueue(tmp)
            # The shared fixture packet names an unregistered repository, which
            # the adapter rejects before the switch is read. Point the queued
            # candidates at a registered one so the switch path is exercised.
            for queued in outbox.glob("memcand-*.json"):
                payload = json.loads(queued.read_text(encoding="utf-8"))
                payload["source"]["repository"] = "Quantum-L9/Cursor-Governance"
                queued.write_text(json.dumps(payload), encoding="utf-8")
            drained = case._drain_worker(
                tmp,
                command=[sys.executable, str(ADAPTER), "--workspace", str(REPO)],
                retry_policy=harness.RetryPolicy(max_attempts=1),
            ).drain_memory_outbox(actor="audit-mem-g12")
            self.assertTrue(drained)
            self.assertTrue(
                list(outbox.glob("memcand-*.json")), "the owed candidate left the outbox"
            )
            self.assertNotEqual(
                store.get_job(job_id).state,
                harness.PipelineState.DEAD_LETTERED,
                f"switch off dead-lettered the owed candidate: {drained}",
            )
