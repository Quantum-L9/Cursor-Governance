"""Lane P1-D2: reserved sequence numbers reach the worker beside the sealed contract.

Spec: docs/campaigns/pec-hardening-2026-12/lanes/P1-D2.md (route A).
"""

from __future__ import annotations

import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from typing import Any

PE_ROOT = Path(__file__).resolve().parents[2]
if str(PE_ROOT) not in sys.path:
    sys.path.append(str(PE_ROOT))

from peer_execution import front_door  # noqa: E402
from peer_execution.autonomy import sequence_allocator  # noqa: E402
from peer_execution.context import build_context_manifest  # noqa: E402

RESERVED_PREFIX = "Reserved sequence numbers for this task"


def _contract(task_id: str) -> dict[str, Any]:
    return {
        "task_id": task_id,
        "program_digest": "a" * 64,
        "contract_digest": "b" * 64,
        "base_sha": "c" * 40,
        "worktree": f"/tmp/{task_id}",
        "objective": "Write the next ADR",
        "writable_paths": ["docs/decisions/**"],
        "validation_commands": ["true"],
        "required_evidence_ids": [],
        "requested_actions": ["local_write"],
    }


def _reserved_lines(manifest: dict[str, Any]) -> list[str]:
    return [
        line
        for line in manifest["worker_instruction"].splitlines()
        if line.startswith(RESERVED_PREFIX)
    ]


class _Adapter:
    """A carrier that records what the front door bound to it."""

    def __init__(self) -> None:
        self.reserved: dict[str, tuple[int, ...]] | None = None
        self.projection: dict[str, Any] | None = None

    def bind_projection(self, projection: dict[str, Any]) -> None:
        self.projection = projection

    def bind_reserved_sequence_numbers(self, reserved: dict[str, tuple[int, ...]]) -> None:
        self.reserved = reserved


class WorkerContextTests(unittest.TestCase):
    def test_two_parallel_tasks_each_receive_their_own_numbers(self) -> None:
        first = build_context_manifest(_contract("TASK-001"), None, {"adr": [41]})
        second = build_context_manifest(_contract("TASK-002"), None, {"adr": [42]})
        self.assertEqual(len(_reserved_lines(first)), 1)
        self.assertEqual(len(_reserved_lines(second)), 1)
        self.assertIn("adr: 41.", _reserved_lines(first)[0])
        self.assertNotIn("42", _reserved_lines(first)[0])
        self.assertIn("adr: 42.", _reserved_lines(second)[0])
        self.assertNotIn("41", _reserved_lines(second)[0])

    def test_a_task_with_no_reservation_receives_none(self) -> None:
        for reserved in (None, {}, {"adr": []}):
            manifest = build_context_manifest(_contract("TASK-003"), None, reserved)
            self.assertEqual(_reserved_lines(manifest), [], reserved)
            self.assertEqual(manifest, build_context_manifest(_contract("TASK-003")))

    def test_the_sealed_contract_and_its_digest_are_unchanged(self) -> None:
        plain = build_context_manifest(_contract("TASK-001"))
        reserved = build_context_manifest(_contract("TASK-001"), None, {"adr": [41]})
        self.assertEqual(reserved["rendered_contract"], plain["rendered_contract"])
        self.assertEqual(reserved["rendered_contract_digest"], plain["rendered_contract_digest"])
        self.assertNotIn("reserved_sequence_numbers", reserved["rendered_contract"])
        # The line is covered by the manifest digest, so the two manifests differ.
        self.assertNotEqual(reserved["manifest_digest"], plain["manifest_digest"])

    def test_a_malformed_reservation_is_refused(self) -> None:
        for bad in ({"adr": "41"}, {"adr": [0]}, {"adr": [True]}, {"adr": [-3]}):
            with self.assertRaises(ValueError, msg=bad):
                build_context_manifest(_contract("TASK-001"), None, bad)


class FrontDoorCarrierTests(unittest.TestCase):
    def test_the_request_defaults_to_no_reservation(self) -> None:
        request = front_door.PeerExecutionRequest(
            workspace=Path("/tmp"), contract=_contract("TASK-001"), agent_ref="a", surface="s"
        )
        self.assertEqual(dict(request.reserved_sequence_numbers), {})

    def test_reserved_numbers_are_bound_to_the_adapter(self) -> None:
        adapter = _Adapter()
        front_door.bind_reserved_sequence_numbers(adapter=adapter, reserved={"adr": [42, 41, 42]})
        self.assertEqual(adapter.reserved, {"adr": (41, 42)})

    def test_no_reservation_binds_nothing(self) -> None:
        adapter = _Adapter()
        front_door.bind_reserved_sequence_numbers(adapter=adapter, reserved={})
        self.assertIsNone(adapter.reserved)

    def test_an_adapter_without_a_carrier_fails_closed(self) -> None:
        with self.assertRaisesRegex(ValueError, "ADAPTER_CANNOT_CARRY_RESERVED_SEQUENCES"):
            front_door.bind_reserved_sequence_numbers(adapter=object(), reserved={"adr": [41]})

    def test_an_adapter_without_a_carrier_is_fine_when_nothing_is_reserved(self) -> None:
        front_door.bind_reserved_sequence_numbers(adapter=object(), reserved=None)

    def test_an_invalid_reservation_is_refused(self) -> None:
        with self.assertRaisesRegex(ValueError, "RESERVED_SEQUENCE_INVALID"):
            front_door.bind_reserved_sequence_numbers(adapter=_Adapter(), reserved={"adr": [0]})


def _git(repo: Path, *args: str) -> str:
    return subprocess.run(
        ["git", "-C", str(repo), *args], check=True, capture_output=True, text=True
    ).stdout.strip()


class FanInStillRefusesTests(unittest.TestCase):
    def test_fan_in_still_refuses_an_unreserved_number(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp)
            _git(repo, "init", "-q")
            _git(repo, "config", "user.email", "t@example.invalid")
            _git(repo, "config", "user.name", "t")
            (repo / "docs/decisions").mkdir(parents=True)
            (repo / "docs/decisions/ADR-0040-base.md").write_text("base\n")
            _git(repo, "add", "-A")
            _git(repo, "commit", "-q", "-m", "base")
            base = _git(repo, "rev-parse", "HEAD")
            (repo / "docs/decisions/ADR-0041-reserved.md").write_text("ok\n")
            (repo / "docs/decisions/ADR-0043-picked-by-hand.md").write_text("no\n")
            _git(repo, "add", "-A")
            _git(repo, "commit", "-q", "-m", "batch")
            head = _git(repo, "rev-parse", "HEAD")
            violations = sequence_allocator.identity_violations(repo, base, head, {41, 42})
            self.assertEqual(len(violations), 1, violations)
            self.assertIn("43", violations[0])


if __name__ == "__main__":
    unittest.main()
