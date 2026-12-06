"""Lane P1-D2: reserved sequence numbers reach the worker beside the sealed contract.

Spec: docs/campaigns/pec-hardening-2026-12/lanes/P1-D2.md (route A).
"""

from __future__ import annotations

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from typing import Any

PE_ROOT = Path(__file__).resolve().parents[2]
if str(PE_ROOT) not in sys.path:
    sys.path.append(str(PE_ROOT))

from conformance.helpers import PROGRAM_DIGEST, valid_contract  # noqa: E402
from peer_execution import front_door  # noqa: E402
from peer_execution.autonomy import sequence_allocator  # noqa: E402
from peer_execution.context import build_context_manifest, load_context_manifest  # noqa: E402
from peer_execution.digests import digest_object  # noqa: E402
from peer_execution.execution import PeerExecutionAdapter  # noqa: E402
from peer_execution.imports import pe_script  # noqa: E402
from peer_execution.models import ProbeContext  # noqa: E402
from peer_execution.profiles import resolve_profile_for_provider  # noqa: E402
from peer_execution.provider import (  # noqa: E402
    CanonicalProviderResult,
    ProviderInvocation,
    ProviderProbe,
)

RESERVED_PREFIX = "Reserved sequence numbers for this task"
_provider_loader = pe_script("provider_loader")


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

    def test_no_reservation_clears_an_earlier_tasks_numbers(self) -> None:
        adapter = _Adapter()
        front_door.bind_reserved_sequence_numbers(adapter=adapter, reserved={"adr": [41]})
        front_door.bind_reserved_sequence_numbers(adapter=adapter, reserved={})
        self.assertEqual(adapter.reserved, {})

    def test_an_adapter_without_a_carrier_fails_closed(self) -> None:
        with self.assertRaisesRegex(ValueError, "ADAPTER_CANNOT_CARRY_RESERVED_SEQUENCES"):
            front_door.bind_reserved_sequence_numbers(adapter=object(), reserved={"adr": [41]})

    def test_an_adapter_without_a_carrier_is_fine_when_nothing_is_reserved(self) -> None:
        front_door.bind_reserved_sequence_numbers(adapter=object(), reserved=None)

    def test_an_invalid_reservation_is_refused(self) -> None:
        with self.assertRaisesRegex(ValueError, "RESERVED_SEQUENCE_INVALID"):
            front_door.bind_reserved_sequence_numbers(adapter=_Adapter(), reserved={"adr": [0]})


class _CapturingProvider:
    """A provider that records the worker instruction each window was handed."""

    provider_id = "cursor-foreground"

    def __init__(self) -> None:
        self.instructions: dict[str, str] = {}

    def probe(self, context: Any) -> ProviderProbe:
        return ProviderProbe(
            status="PASS",
            evidence=({"type": "synthetic_probe"},),
            observed_capabilities=("inspect",),
        )

    def invoke(self, request: Any) -> ProviderInvocation:
        manifest = load_context_manifest(request.context_manifest_ref)
        self.instructions[manifest["task_id"]] = manifest["worker_instruction"]
        return ProviderInvocation(
            status="PASS",
            result=CanonicalProviderResult(
                execution_id=request.execution_id,
                status="PASS",
                structured_payload={
                    "candidate_sha": None,
                    "changed_files": [],
                    "validation_results": [],
                    "residual_unknowns": [],
                },
                provider_metadata={"provider": self.provider_id},
                observed_capabilities=("inspect",),
            ),
        )

    def poll(self, request: Any, state: Any) -> ProviderInvocation:
        return ProviderInvocation(status="PASS", state=state)

    def cancel(self, request: Any, state: Any) -> ProviderInvocation:
        return ProviderInvocation(status="UNSUPPORTED", state=state)


def _real_contract(task_id: str) -> dict[str, Any]:
    contract = valid_contract(task_id=task_id)
    contract["validation_commands"] = ["python3 -V"]
    contract.pop("contract_digest", None)
    contract["contract_digest"] = digest_object(contract)
    return contract


class RealAdapterDeliveryTests(unittest.TestCase):
    """Through the real PeerExecutionAdapter: the line reaches the window's context."""

    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        runtime = Path(self.tmp.name) / "runtime"
        self.provider = _CapturingProvider()
        profile = resolve_profile_for_provider(
            _provider_loader.subsystem_root(),
            _provider_loader.repository_root(),
            "cursor-foreground",
            "worker-read-only",
        )
        self.adapter = PeerExecutionAdapter(
            runtime,
            descriptor=_provider_loader.descriptor_for("cursor-foreground"),
            provider=self.provider,
            execution_profile=profile,
        )
        self.adapter.probe(
            ProbeContext(
                repository_root=str(_provider_loader.repository_root()),
                runtime_root=str(runtime),
                program_lock_digest=PROGRAM_DIGEST,
            )
        )

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def _dispatch(self, task_id: str, reserved: dict[str, list[int]] | None) -> str:
        front_door.dispatch_provider(
            contract=_real_contract(task_id),
            adapter=self.adapter,
            reserved_sequence_numbers=reserved,
        )
        return self.provider.instructions[task_id]

    def test_two_tasks_each_reach_the_worker_with_their_own_numbers(self) -> None:
        first = self._dispatch("TASK-001", {"adr": [41]})
        second = self._dispatch("TASK-002", {"adr": [42]})
        self.assertIn("adr: 41.", first)
        self.assertNotIn("adr: 42", first)
        self.assertIn("adr: 42.", second)
        self.assertNotIn("adr: 41", second)

    def test_a_task_after_a_reserved_one_on_the_same_adapter_receives_none(self) -> None:
        self._dispatch("TASK-001", {"adr": [41]})
        plain = self._dispatch("TASK-002", None)
        self.assertNotIn(RESERVED_PREFIX, plain)


class RunnerCitationTests(unittest.TestCase):
    """The runner reads the P1-D citation and fails closed on a bad one."""

    def setUp(self) -> None:
        import importlib.util

        spec = importlib.util.spec_from_file_location(
            "p1d2_builder_run_campaign", PE_ROOT / "scripts/run_campaign.py"
        )
        assert spec is not None and spec.loader is not None
        self.mod = importlib.util.module_from_spec(spec)
        sys.modules["p1d2_builder_run_campaign"] = self.mod
        spec.loader.exec_module(self.mod)
        self.tmp = tempfile.TemporaryDirectory()
        self.workspace = Path(self.tmp.name)
        self.dispatch = self.workspace / "receipts/sequence-allocations/dispatch"
        self.dispatch.mkdir(parents=True)

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def _cite(self, task_id: str, body: Any) -> None:
        text = body if isinstance(body, str) else json.dumps(body)
        (self.dispatch / f"{task_id}.json").write_text(text, encoding="utf-8")

    def test_a_cited_reservation_is_read(self) -> None:
        self._cite("TASK-001", {"task_id": "TASK-001", "sequence": "adr", "numbers": [42, 41]})
        self.assertEqual(
            self.mod._cited_sequence_reservation(self.workspace, "TASK-001"), {"adr": (41, 42)}
        )

    def test_no_citation_is_no_reservation(self) -> None:
        self.assertEqual(self.mod._cited_sequence_reservation(self.workspace, "TASK-009"), {})

    def test_a_bad_citation_fails_closed(self) -> None:
        bad = {
            "TASK-001": "{not json",
            "TASK-002": {"task_id": "TASK-999", "sequence": "adr", "numbers": [41]},
            "TASK-003": {"task_id": "TASK-003", "sequence": "adr", "numbers": [0]},
            "TASK-004": {"task_id": "TASK-004", "sequence": "", "numbers": [41]},
        }
        for task_id, body in bad.items():
            self._cite(task_id, body)
            with self.assertRaises(self.mod.CampaignError, msg=task_id) as caught:
                self.mod._cited_sequence_reservation(self.workspace, task_id)
            self.assertEqual(caught.exception.error_code, "SEQUENCE_RESERVATION_INVALID")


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
