#!/usr/bin/env python3
"""Map a MemoryCandidate on stdin to a canonical memory write (stage C10).

The candidate's statement is admitted through the memory control plane
(``ops/memory``) as an ``insight`` with a stable idempotency key; memory
decides admission, dedup and quarantine, and its receipt is the verdict.
Nothing here calls a provider. Memory ADR-111: the namespace request is the
organization namespace, and ``provenance.repository`` is the candidate's
recorded source repository (registry match, answered with its ``owner/name``),
or the drain workspace's repository when the candidate records none. A recorded
repository that matches no registry slug fails closed.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
from collections.abc import Mapping
from pathlib import Path
from typing import Any

_REPO = Path(__file__).resolve().parents[4]
if str(_REPO) not in sys.path:
    sys.path.insert(0, str(_REPO))

SOURCE = "generated-data"

#: Automatic PE/SGD ingest is on unless this is exactly ``0``: operator
#: decision M-DIR-CG-26, CANONICAL_LAW MEMORY_ON_V1 (superseding MEM3/MEM16). Its trigger is the
#: Program Execution delivery worker draining its outbox, neither a session end
#: nor a publication, so it has its own switch. Same semantics as
#: ``ops/scripts/lib/publish_memory_switch.py``.
WRITES_SWITCH = "L9_MEMORY_PE_INGEST_WRITES"
#: Reported while off, with exit 0. Not ``rejected``: the delivery worker
#: deletes a rejected candidate; a deferred one stays queued and owed, with no
#: failed attempt and no dead letter (delivery_worker.drain_memory_outbox).
DEFERRED_STATUS = "deferred"

#: The only control-plane outcomes, absent a write receipt, that are a definitive
#: verdict on the candidate itself: a refusal of its content or envelope
#: (``REJECTED``), a quarantine, or a replayed key under new content. Retrying
#: cannot change them, so they are reported ``rejected``. Every other
#: non-receipt outcome (``UNAUTHORIZED_NAMESPACE``, an unavailable, timed-out
#: or unbound runtime, an unvalidated receipt, a relay) says nothing about the
#: candidate and leaves it owed: CANONICAL_LAW §8.18 item 3 (owed entries stay
#: owed) and §8.24 item 4 (``AuthorizationError`` is ``UNAUTHORIZED_NAMESPACE``,
#: not ``REJECTED``). Audit finding F-memon-01.
DEFINITIVE_REFUSALS = frozenset({"REJECTED", "QUARANTINED", "IDEMPOTENCY_CONFLICT"})


def _owed(
    candidate_id: str, namespace: str, repository: str, outcome: str, error: str
) -> dict[str, Any]:
    """A deferred verdict naming the outcome that kept the candidate owed."""
    print(
        f"ingest_memory_candidate: write not admitted ({outcome}); the candidate stays owed",
        file=sys.stderr,
    )
    return {
        "status": DEFERRED_STATUS,
        "candidate_id": candidate_id,
        "group_id": namespace,
        "repository": repository,
        "outcome": outcome,
        "error": error,
    }


def writes_enabled() -> bool:
    """True unless the operator switched automatic PE/SGD ingest off (``0``)."""
    return os.environ.get(WRITES_SWITCH, "").strip() != "0"


#: ``owner/name`` as Memory's ``require_repository`` accepts it (ADR-111).
_OWNER_NAME = re.compile(r"^[A-Za-z0-9](?:[A-Za-z0-9-]{0,38})/[A-Za-z0-9._-]{1,100}$")


def _registry_slug_for(recorded: str, registry: Mapping[str, Any]) -> str | None:
    """The registry slug whose name or alias is the candidate's recorded repository."""
    from ops.memory.namespace_context import aliases_for

    repos = registry.get("repos") or {}
    if recorded in repos:
        return recorded
    needle = recorded.lower()
    for slug in repos:
        names = aliases_for(registry, str(slug))
        if any(name.lower() == needle for name in names):
            return str(slug)
        for name in names:
            basename = name.rsplit("/", 1)[-1]
            if basename and basename.lower() == needle:
                return str(slug)
        if needle == str(slug).lower():
            return str(slug)
    return None


def _source_repository(source: Mapping[str, Any]) -> str | None:
    """The candidate's true source repository as ``owner/name``, or ``None`` if unrecorded.

    The recorded value is matched against the namespace registry and answered with
    that slug's registered ``github`` coordinate, so a legacy slug, an alias or a
    bare name all reach the one canonical ``owner/name``. A recorded repository the
    registry does not know, or whose coordinate is not ``owner/name``, fails closed:
    a record is never attributed to a guessed repository.
    """
    recorded = str(source.get("repository") or "").strip()
    if not recorded:
        return None
    from ops.memory.namespace_context import load_registry

    registry = load_registry()
    slug = _registry_slug_for(recorded, registry)
    if slug is None:
        raise RuntimeError(
            f"write blocked: no namespace match for candidate.source.repository={recorded}"
        )
    github = str(((registry.get("repos") or {}).get(slug) or {}).get("github") or "").strip()
    if not _OWNER_NAME.fullmatch(github):
        raise RuntimeError(
            f"write blocked: registry slug {slug!r} for candidate.source.repository={recorded} "
            "has no owner/name coordinate"
        )
    return github


def _candidate_from_stdin(raw: bytes) -> dict[str, Any]:
    parsed = json.loads(raw.decode("utf-8") if raw else "{}")
    if not isinstance(parsed, Mapping):
        raise ValueError("stdin must be a MemoryCandidate object")
    if str(parsed.get("kind") or "") != "MemoryCandidate":
        raise ValueError("stdin kind must be MemoryCandidate")
    return dict(parsed)


#: Hook-lane surface for automatic SGD ingest (ADR-0033 B7). A PE *worker*
#: reading or writing memory for its own task is on the agent lane and uses
#: the public ``l9-memory`` surface instead.
HOOK_SURFACE = "pe-sgd-ingest"


def _memory_client(session_id: str | None) -> Any:
    from ops.memory.control_plane_client import MemoryControlPlaneClient
    from ops.memory.runtime_binding import resolve_runtime_binding

    return MemoryControlPlaneClient(
        resolve_runtime_binding(), session_id=session_id, surface=HOOK_SURFACE
    )


def resolve_target(candidate: Mapping[str, Any], *, workspace: Path) -> tuple[str, str]:
    """The ``(namespace, repository)`` this candidate is written to; raises when not honest.

    Memory ADR-111: every generated candidate is written to the organization
    namespace, and its repository identity is ``provenance.repository``. The
    repository is the candidate's recorded source when it has one, whatever
    workspace the drain runs in; only an unrecorded candidate falls back to the
    drain workspace's own repository. The recorded repository is never turned
    into an explicit namespace request: that request is the operator's lever, and
    an explicit legacy slug would bypass the organization namespace.
    """
    from ops.memory.namespace_context import (
        ORG_NAMESPACE,
        forbidden_namespaces,
        load_registry,
        resolve_namespace_context,
    )

    source = candidate.get("source")
    if not isinstance(source, Mapping):
        raise ValueError("candidate.source is required")
    repository = _source_repository(source)
    if repository is not None:
        namespace: str | None = ORG_NAMESPACE
    else:
        context = resolve_namespace_context(workspace)
        namespace = context.write_namespace_hint
        repository = context.repository
        if not namespace:
            raise RuntimeError(
                "write blocked: " + ("; ".join(context.warnings) or "namespace unresolved")
            )
        if not repository:
            raise RuntimeError(
                "write blocked: the drain workspace has no owner/name repository identity, "
                "and the candidate records none (Memory ADR-111 provenance.repository)"
            )
    if namespace in forbidden_namespaces(load_registry()):
        raise RuntimeError(f"write blocked: namespace {namespace!r} is forbidden for writes")
    return namespace, repository


def resolve_namespace(candidate: Mapping[str, Any], *, workspace: Path) -> str:
    """The namespace request for this candidate; raises when it cannot be honest."""
    return resolve_target(candidate, workspace=workspace)[0]


def ingest_candidate(
    candidate: Mapping[str, Any],
    *,
    dry_run: bool = False,
    client: Any = None,
    workspace: str | Path | None = None,
) -> dict[str, Any]:
    knowledge = candidate.get("knowledge")
    source = candidate.get("source")
    if not isinstance(knowledge, Mapping) or not isinstance(source, Mapping):
        raise ValueError("candidate.knowledge and candidate.source are required")
    statement = str(knowledge.get("statement") or "").strip()
    if not statement:
        raise ValueError("candidate.knowledge.statement is required")
    candidate_id = str(candidate.get("candidate_id") or "")
    if not candidate_id:
        raise ValueError("candidate.candidate_id is required")
    workspace_path = Path(workspace or os.getcwd()).expanduser().resolve()
    namespace, repository = resolve_target(candidate, workspace=workspace_path)
    tags = tuple(
        str(tag)
        for tag in ("sgd", knowledge.get("primary_class"), source.get("campaign_id"))
        if tag
    )
    if dry_run:
        return {
            "status": "accepted",
            "dry_run": True,
            "candidate_id": candidate_id,
            "memory_id": candidate_id,
            "write_receipt_id": candidate_id,
            "group_id": namespace,
            "repository": repository,
        }
    if not writes_enabled():
        print(
            f"ingest_memory_candidate: write off ({WRITES_SWITCH}=0; "
            "CANONICAL_LAW MEMORY_ON_V1); the candidate stays owed",
            file=sys.stderr,
        )
        return {
            "status": DEFERRED_STATUS,
            "candidate_id": candidate_id,
            "group_id": namespace,
            "repository": repository,
            "error": f"automatic writes off ({WRITES_SWITCH}=0)",
        }
    client = client or _memory_client(str(source.get("packet_id") or "") or None)
    if not client.binding.ok:
        return _owed(
            candidate_id,
            namespace,
            repository,
            "BINDING_FAILED",
            "memory runtime unbound: " + "; ".join(client.binding.reasons),
        )
    outcome = client.write(
        statement,
        workspace=str(workspace_path),
        namespace=namespace,
        memory_class="insight",
        tags=tags,
        idempotency_key=f"sgd:{candidate_id}",
        source=SOURCE,
        source_id=candidate_id,
        repository=repository,
    )
    receipt = outcome.receipt
    if receipt is None:
        outcome_status = str(getattr(outcome.status, "value", outcome.status))
        error = f"write not admitted: {outcome_status}: {outcome.error or ''}"
        if outcome_status in DEFINITIVE_REFUSALS:
            raise RuntimeError(error)
        return _owed(candidate_id, namespace, repository, outcome_status, error)
    status = "accepted" if receipt.status == "admitted" else receipt.status
    if receipt.status == "duplicate":
        status = "deduplicated"
    return {
        "status": status,
        "candidate_id": candidate_id,
        "memory_id": receipt.record_id or candidate_id,
        "write_receipt_id": receipt.receipt_id,
        "group_id": namespace,
        "repository": repository,
        "result": {
            "status": receipt.status,
            "record_id": receipt.record_id,
            "admission_reasons": list(receipt.admission_reasons),
            "warnings": list(receipt.warnings),
        },
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--workspace", default=None)
    args = parser.parse_args(argv)
    try:
        candidate = _candidate_from_stdin(sys.stdin.buffer.read())
        result = ingest_candidate(candidate, dry_run=args.dry_run, workspace=args.workspace)
    except Exception as exc:
        json.dump({"status": "rejected", "error": str(exc)}, sys.stdout, sort_keys=True)
        sys.stdout.write("\n")
        return 1
    json.dump(result, sys.stdout, sort_keys=True)
    sys.stdout.write("\n")
    # Deferred exits 0: it is a verdict the delivery worker keeps owed, not a
    # command failure its transport would raise on (MEM-G12, MEM-R5).
    return 0 if str(result.get("status")) in {"accepted", "deduplicated", DEFERRED_STATUS} else 1


if __name__ == "__main__":
    raise SystemExit(main())
