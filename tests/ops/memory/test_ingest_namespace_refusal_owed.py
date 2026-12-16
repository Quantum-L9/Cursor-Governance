"""A namespace refusal leaves a generated MemoryCandidate owed (audit finding F-memon-01).

Under default-ON PE/SGD ingest to the ``quantum-l9`` org namespace, a write the
server refuses for want of a grant (``AuthorizationError`` / JSON-RPC ``-32010``
-> ``UNAUTHORIZED_NAMESPACE``) is not a verdict on the candidate. CANONICAL_LAW
§8.24 item 4: it is ``UNAUTHORIZED_NAMESPACE``, not ``REJECTED``; §8.18 item 3:
owed entries stay owed. The adapter reports ``deferred`` (exit 0), which the
delivery worker keeps queued; a definitive content refusal is still ``rejected``.
"""

from __future__ import annotations

import importlib.util
import io
import json
import os
import shutil
import sys
import tempfile
import types
import unittest
from pathlib import Path
from typing import Any
from unittest.mock import patch

REPO = Path(__file__).resolve().parents[3]
GENERATED_DATA = REPO / "environment" / "agents" / "generated-data"
TESTS = GENERATED_DATA / "tests"
ADAPTER = GENERATED_DATA / "adapters" / "ingest_memory_candidate.py"


def _load(name: str, path: Path) -> Any:
    spec = importlib.util.spec_from_file_location(name, path)
    if spec is None or spec.loader is None:
        raise RuntimeError(path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _candidate() -> dict[str, Any]:
    return {
        "kind": "MemoryCandidate",
        "candidate_id": "memcand-memon01refusal0001",
        "source": {
            "agent_id": "cursor",
            "campaign_id": "campaign-1",
            "action_id": "TASK-1",
            "packet_id": "packet-1",
            "repository": "Quantum-L9/Cursor-Governance",
        },
        "knowledge": {
            "unit_id": "unit-1",
            "statement": "Task TASK-1 changed files: README.md",
            "primary_class": "implementation_surface",
        },
    }


class _RefusedOutcome:
    """A control-plane outcome that carries no write receipt."""

    def __init__(self, status: str, error: str) -> None:
        self.receipt = None
        self.status = types.SimpleNamespace(value=status)
        self.ok = False
        self.error = error


class _RefusingClient:
    def __init__(self, status: str, error: str = "refused", *, bound: bool = True) -> None:
        self.binding = types.SimpleNamespace(
            ok=bound, reasons=() if bound else ("no governance .venv",)
        )
        self.calls: list[dict[str, Any]] = []
        self._refusal = (status, error)

    def write(self, content: str, **kwargs: Any) -> _RefusedOutcome:
        self.calls.append({"content": content, **kwargs})
        return _RefusedOutcome(*self._refusal)


#: The drain's command: run the adapter's main() with a Memory client that refuses
#: every write with the outcome named in argv[1]; argv[2] is the adapter path.
_REFUSING_ADAPTER = """
import importlib.util, sys, types
status, adapter = sys.argv[1], sys.argv[2]
spec = importlib.util.spec_from_file_location("refusing_adapter", adapter)
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)

class Outcome:
    receipt = None
    ok = False
    error = "AuthorizationError: principal grant does not cover quantum-l9 (-32010)"
    status = types.SimpleNamespace(value=status)

class Client:
    binding = types.SimpleNamespace(ok=True, reasons=())
    def write(self, content, **kwargs):
        return Outcome()

module._memory_client = lambda *_a: Client()
raise SystemExit(module.main(sys.argv[3:]))
"""


class NamespaceRefusalStaysOwedTests(unittest.TestCase):
    def setUp(self) -> None:
        self.module = _load("memon01_ingest_memory_candidate", ADAPTER)
        env = dict(os.environ)
        env.pop("L9_MEMORY_PE_INGEST_WRITES", None)  # default ON (MEMORY_ON_V1)
        switch = patch.dict("os.environ", env, clear=True)
        switch.start()
        self.addCleanup(switch.stop)

    def _ingest(self, client: Any) -> dict[str, Any]:
        with patch.object(sys, "stderr", io.StringIO()):
            result: dict[str, Any] = self.module.ingest_candidate(
                _candidate(), client=client, workspace=REPO
            )
        return result

    def test_memon_01_non_definitive_refusals_defer(self) -> None:
        for status in (
            "UNAUTHORIZED_NAMESPACE",
            "CANONICAL_UNAVAILABLE",
            "TIMEOUT",
            "BINDING_FAILED",
            "INVALID_RECEIPT",
            "VALIDATION_UNAVAILABLE",
            "RELAYED",
        ):
            with self.subTest(outcome=status):
                client = _RefusingClient(status)
                result = self._ingest(client)
                self.assertEqual(len(client.calls), 1)
                self.assertEqual(result["status"], "deferred")
                self.assertEqual(result["outcome"], status)
                self.assertEqual(result["group_id"], "quantum-l9")

    def test_memon_01_unbound_runtime_defers_without_a_write(self) -> None:
        client = _RefusingClient("OK", bound=False)
        result = self._ingest(client)
        self.assertEqual(client.calls, [])
        self.assertEqual(result["status"], "deferred")
        self.assertEqual(result["outcome"], "BINDING_FAILED")

    def test_memon_01_definitive_refusals_stay_rejected(self) -> None:
        for status in ("REJECTED", "QUARANTINED", "IDEMPOTENCY_CONFLICT"):
            with self.subTest(outcome=status), self.assertRaisesRegex(RuntimeError, status):
                self._ingest(_RefusingClient(status))

    def test_memon_01_main_exits_zero_deferred_on_namespace_refusal(self) -> None:
        stdin = types.SimpleNamespace(buffer=io.BytesIO(json.dumps(_candidate()).encode("utf-8")))
        stdout = io.StringIO()
        client = _RefusingClient("UNAUTHORIZED_NAMESPACE", "AuthorizationError (-32010)")
        with (
            patch.object(sys, "stdin", stdin),
            patch.object(sys, "stdout", stdout),
            patch.object(sys, "stderr", io.StringIO()),
            patch.object(self.module, "_memory_client", lambda *_a: client),
        ):
            code = self.module.main(["--workspace", str(REPO)])
        payload = json.loads(stdout.getvalue())
        self.assertEqual(code, 0)
        self.assertEqual(payload["status"], "deferred")
        self.assertEqual(payload["outcome"], "UNAUTHORIZED_NAMESPACE")

    def _drain(self, outcome: str) -> tuple[Any, Path, str, Any, list[dict[str, Any]]]:
        harness = _load(
            "memon01_drain_harness", TESTS / "integration" / "test_memory_outbox_drain.py"
        )
        raw = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, raw, True)
        tmp = Path(raw)
        case = harness.MemoryOutboxDrainTests()
        _worker, outbox, job_id, store = case._enqueue(tmp)
        # The shared fixture packet names an unregistered repository, which the
        # adapter rejects before any write; point the queued candidates at a
        # registered one so the write path (and its refusal) is exercised.
        for queued in outbox.glob("memcand-*.json"):
            payload = json.loads(queued.read_text(encoding="utf-8"))
            payload["source"]["repository"] = "Quantum-L9/Cursor-Governance"
            queued.write_text(json.dumps(payload), encoding="utf-8")
        drained = case._drain_worker(
            tmp,
            command=[
                sys.executable,
                "-c",
                _REFUSING_ADAPTER,
                outcome,
                str(ADAPTER),
                "--workspace",
                str(REPO),
            ],
            retry_policy=harness.RetryPolicy(max_attempts=1),
        ).drain_memory_outbox(actor="audit-memon-01")
        return harness, outbox, job_id, store, drained

    def test_memon_01_drain_keeps_a_namespace_refused_candidate_owed(self) -> None:
        harness, outbox, job_id, store, drained = self._drain("UNAUTHORIZED_NAMESPACE")
        self.assertTrue(drained)
        self.assertEqual({item["status"] for item in drained}, {"deferred"}, drained)
        self.assertTrue(list(outbox.glob("memcand-*.json")), "the owed candidate left the outbox")
        self.assertNotIn(
            store.get_job(job_id).state,
            {harness.PipelineState.DESTINATION_REJECTED, harness.PipelineState.DEAD_LETTERED},
            f"a namespace refusal discarded the owed candidate: {drained}",
        )

    def test_memon_01_drain_still_rejects_a_content_refusal(self) -> None:
        harness, outbox, job_id, store, drained = self._drain("REJECTED")
        self.assertTrue(drained)
        self.assertEqual({item["status"] for item in drained}, {"rejected"}, drained)
        self.assertFalse(list(outbox.glob("memcand-*.json")))
        self.assertEqual(store.get_job(job_id).state, harness.PipelineState.DESTINATION_REJECTED)


if __name__ == "__main__":
    unittest.main()
