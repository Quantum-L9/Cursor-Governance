"""Auditor tests for lane P1-D2 (by the campaign auditor; builders never edit this file).

Spec: docs/campaigns/pec-hardening-2026-12/lanes/P1-D2.md. The lane exists because a reserved
ADR number never reached the worker. The front door now carries the numbers and the context
adds a line, but delivery has to hold end to end, through the real pieces:

* the campaign runner reads the task's P1-D citation
  (`receipts/sequence-allocations/dispatch/<task_id>.json`, the lane's named source) into the
  `PeerExecutionRequest` it builds;
* the real `PeerExecutionAdapter` carries the numbers, so a reserved task is dispatched
  rather than refused with ADAPTER_CANNOT_CARRY_RESERVED_SEQUENCES.
"""

from __future__ import annotations

import importlib.util
import json
import sys
import tempfile
import unittest
from pathlib import Path
from typing import Any
from unittest.mock import patch

PE_ROOT = Path(__file__).resolve().parents[2]
if str(PE_ROOT) not in sys.path:
    sys.path.append(str(PE_ROOT))

from peer_execution import front_door  # noqa: E402
from peer_execution.execution import PeerExecutionAdapter  # noqa: E402


def _load(name: str, path: Path) -> Any:
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


class _Captured(Exception):
    """Raised by the stub front door so the captured request ends the run."""


class ReservedSequenceDeliveryAuditTests(unittest.TestCase):
    def setUp(self) -> None:
        self.campaign = _load("p1d2_audit_run_campaign", PE_ROOT / "scripts/run_campaign.py")
        self.tmp = tempfile.TemporaryDirectory()
        self.workspace = Path(self.tmp.name)

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def _request_for(self, task_id: str) -> Any:
        captured: list[Any] = []

        def execute(request: Any) -> dict[str, Any]:
            captured.append(request)
            raise _Captured

        pipeline = type(
            "Pipeline",
            (),
            {
                "PeerExecutionRequest": front_door.PeerExecutionRequest,
                "RetryReceiptUnrecorded": front_door.RetryReceiptUnrecorded,
                "execute": staticmethod(execute),
            },
        )
        campaign = self.campaign
        with (
            patch.object(campaign, "_peer_pipeline", return_value=pipeline),
            patch.object(campaign, "bound_projection_context", return_value=None),
            patch.object(campaign, "_peer_identity", return_value=("agent", "surface", None)),
            patch.object(campaign, "_live_controller_attempt", return_value=None),
            self.assertRaises(_Captured),
        ):
            campaign._run_peer_execution(self.workspace, {"task_id": task_id}, {"task_id": task_id})
        return captured[0]

    def test_the_runner_delivers_the_cited_reservation(self) -> None:
        citation = (
            self.workspace / "receipts" / "sequence-allocations" / "dispatch" / "TASK-001.json"
        )
        citation.parent.mkdir(parents=True)
        citation.write_text(
            json.dumps(
                {
                    "schema": "l9.campaign-sequence-allocation.citation.v1",
                    "target": "TARGET-001",
                    "task_id": "TASK-001",
                    "sequence": "adr",
                    "numbers": [7],
                }
            ),
            encoding="utf-8",
        )
        request = self._request_for("TASK-001")
        self.assertEqual(dict(request.reserved_sequence_numbers), {"adr": (7,)})

    def test_a_task_without_a_citation_carries_no_reservation(self) -> None:
        """The other direction: no citation, no reservation."""
        request = self._request_for("TASK-002")
        self.assertEqual(dict(request.reserved_sequence_numbers), {})

    def test_the_real_adapter_carries_a_reservation(self) -> None:
        adapter = PeerExecutionAdapter.__new__(PeerExecutionAdapter)
        front_door.bind_reserved_sequence_numbers(adapter=adapter, reserved={"adr": [7]})
