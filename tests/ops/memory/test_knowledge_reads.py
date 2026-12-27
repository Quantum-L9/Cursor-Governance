"""Reads that ask for knowledge, from any workspace (CANONICAL_LAW MEMORY_BEFORE_WORK_V1).

L9-UNIVERSAL-AGENT-MEMORY-01 G6 and G7: session closes no longer spend the read budget, and a
workspace holding several repositories reads the organization namespace they all share.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

from memory_boundary_fixtures import health_payload, hydration_payload

from ops.memory import hosted_hook_transport as hht
from ops.memory import hydration as hyd
from ops.memory import namespace_context as nc
from ops.memory.control_plane_client import MemoryControlPlaneClient, OutcomeStatus

CLASSES = ("decision", "insight")


def _hydrate(client: MemoryControlPlaneClient, **kwargs: Any) -> Any:
    return client.hydrate(
        "resume task",
        workspace="/tmp/workspace",
        write_namespace_hint="quantum-l9",
        read_namespace_hints=("quantum-l9",),
        **kwargs,
    )


def test_a_local_hydrate_names_only_the_asked_classes(bound, fake_cli) -> None:
    fake_cli.reply("hydrate", 0, hydration_payload("r1"))
    client = MemoryControlPlaneClient(bound, runner=fake_cli.run, session_id="s")
    assert _hydrate(client, memory_classes=CLASSES).status is OutcomeStatus.OK
    argv = fake_cli.last("hydrate")
    assert [argv[i + 1] for i, a in enumerate(argv) if a == "--memory-class"] == list(CLASSES)
    _hydrate(client)
    assert "--memory-class" not in fake_cli.last("hydrate"), "asking for nothing changes nothing"


def test_the_hosted_wire_accepts_the_class_selector() -> None:
    """The hosted read refuses any argument its contract does not declare."""
    assert "memory_classes" in hht.HYDRATE_FIELDS


def test_a_multi_repository_root_reads_the_organization_namespace(
    tmp_path: Path, monkeypatch, bound, fake_cli
) -> None:
    """Observed 2026-12-25: a prefetch from such a root ended in NAMESPACE_UNRESOLVED."""
    context = nc.NamespaceContext(
        workspace=str(tmp_path),
        git_root=None,
        repository_identity=None,
        write_namespace_hint=None,
        read_namespace_hints=(),
        method=nc.METHOD_AMBIGUOUS,
        candidates=("cursor-governance", "pr-repair"),
    )
    monkeypatch.setattr(hyd, "resolve_namespace_context", lambda *_a, **_k: context)
    fake_cli.reply("health", 0, health_payload()).reply("hydrate", 0, hydration_payload("r1"))
    client = MemoryControlPlaneClient(bound, runner=fake_cli.run, session_id="s")
    result = hyd.canonical_hydrate(tmp_path, task="fix the gate", client=client)
    assert result.status == "OK"
    assert result.requested_namespaces == (nc.ORG_NAMESPACE,)
    argv = fake_cli.last("hydrate")
    assert argv[argv.index("--namespace") + 1] == nc.ORG_NAMESPACE
    assert "--group-id" not in argv, "a read names no write namespace"
