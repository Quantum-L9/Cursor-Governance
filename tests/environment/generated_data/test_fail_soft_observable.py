"""Fail-soft outbox drains stay fail-soft and are never silent (CICV-D1).

The opportunistic memory-outbox drains in DeliveryWorker.run_batch and in the
ingress adapter must not fail the work they precede, but a drain fault is
reported with its traceback instead of being dropped by ``except: pass``.
"""

from __future__ import annotations

import importlib.util
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[3]
GENERATED = ROOT / "environment" / "agents" / "generated-data"
ORCHESTRATION = GENERATED / "orchestration"
# The orchestration modules import one another by bare name; runtime_paths
# lives in environment/agents, which also holds a `tools` package, so it is
# appended and never shadows the repository's own `tools` in a shared run.
if str(ORCHESTRATION) not in sys.path:
    sys.path.insert(0, str(ORCHESTRATION))
if str(ROOT / "environment" / "agents") not in sys.path:
    sys.path.append(str(ROOT / "environment" / "agents"))

from delivery_worker import DeliveryWorker, DeliveryWorkerConfiguration  # noqa: E402
from state_store import PipelineStateStore  # noqa: E402


def _worker(tmp: Path) -> DeliveryWorker:
    return DeliveryWorker(
        DeliveryWorkerConfiguration(
            repository_root=str(ROOT),
            database_path=str(tmp / "pipeline.sqlite3"),
            memory_mode="outbox",
            memory_outbox=str(tmp / "outbox" / "memory"),
            route_outbox_root=str(tmp / "routes"),
        ),
        store=PipelineStateStore(tmp / "pipeline.sqlite3"),
    )


class RunBatchPreDrainTest(unittest.TestCase):
    def test_a_drain_fault_is_logged_and_the_batch_still_runs(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            worker = _worker(Path(tmp))
            with (
                patch.object(worker, "drain_memory_outbox", side_effect=OSError("disk full")),
                patch.object(worker, "run_once", return_value=None) as run_once,
                self.assertLogs("delivery_worker", level="WARNING") as logs,
            ):
                self.assertEqual(worker.run_batch(actor="t", limit=3), [])
            run_once.assert_called_once_with(actor="t")
            self.assertEqual(len(logs.records), 1)
            record = logs.records[0]
            self.assertIn("pre-drain failed", record.getMessage())
            self.assertIsNotNone(record.exc_info)
            self.assertIsInstance(record.exc_info[1], OSError)

    def test_a_clean_drain_logs_nothing(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            worker = _worker(Path(tmp))
            with (
                patch.object(worker, "drain_memory_outbox", return_value=[]),
                patch.object(worker, "run_once", return_value=None),
                self.assertNoLogs("delivery_worker", level="WARNING"),
            ):
                self.assertEqual(worker.run_batch(actor="t", limit=3), [])


def _load_ingest():
    spec = importlib.util.spec_from_file_location(
        "cicv_d1_ingress_ingest", GENERATED / "ingress" / "ingest.py"
    )
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class _Result:
    enqueued = True

    def to_dict(self) -> dict[str, str]:
        return {"status": "delivered"}


class _Worker:
    def __init__(self, *args: object, **kwargs: object) -> None:
        pass

    def run_once(self, **kwargs: object) -> _Result:
        return _Result()

    def drain_memory_outbox(self, **kwargs: object) -> None:
        raise RuntimeError("memory endpoint unreachable")


class IngressDrainTest(unittest.TestCase):
    def test_a_drain_fault_after_ingest_is_logged_and_the_result_stands(self) -> None:
        ingest = _load_ingest()
        pipeline = (None, None, lambda path: path, _Worker, lambda **kwargs: kwargs)
        configured = {"memory_mode": "outbox", "memory_endpoint": None, "memory_command": None}
        with tempfile.TemporaryDirectory() as tmp:
            with (
                patch.object(ingest, "_load_pipeline", return_value=pipeline),
                patch.object(ingest, "_delivery_configuration", return_value=configured),
                patch.object(ingest, "generated_data_outbox_root", return_value=Path(tmp)),
                self.assertLogs(ingest._LOG.name, level="WARNING") as logs,
            ):
                result = ingest._run_delivery_if_configured(
                    repository_root=Path(tmp),
                    database_path=Path(tmp) / "pipeline.sqlite3",
                    job_id="job-1",
                    actor="t",
                )
        self.assertEqual(result, {"status": "delivered"})
        self.assertEqual(len(logs.records), 1)
        self.assertIn("job-1", logs.records[0].getMessage())
        self.assertIsInstance(logs.records[0].exc_info[1], RuntimeError)


if __name__ == "__main__":
    unittest.main()
