from __future__ import annotations

import hashlib
import json
import os
import subprocess
import sys
import tempfile
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Protocol
from urllib.error import HTTPError, URLError
from urllib.request import Request

_OPS_LIB = Path(__file__).resolve().parents[4] / "ops" / "lib"
if str(_OPS_LIB) not in sys.path:
    sys.path.insert(0, str(_OPS_LIB))

from safe_https import exchange  # noqa: E402

_PACKAGE_ROOT = Path(__file__).resolve().parent.parent
_AGENTS_ROOT = Path(__file__).resolve().parents[2]
if str(_AGENTS_ROOT) not in sys.path:
    sys.path.insert(0, str(_AGENTS_ROOT))
try:
    from runtime_paths import memory_outbox_root as _memory_outbox_root
except ImportError:  # pragma: no cover - isolated adapter load without agents root

    def _memory_outbox_root() -> Path:
        return _PACKAGE_ROOT / ".runtime" / "memory-outbox"


_MEMORY_OUTBOX_DIR = _memory_outbox_root()


class GraphitiAdapterError(RuntimeError):
    """Raised when governed memory delivery cannot be completed safely."""


@dataclass(frozen=True)
class MemoryCandidate:
    schema_version: str
    kind: str
    candidate_id: str
    source: Mapping[str, Any]
    knowledge: Mapping[str, Any]
    governance: Mapping[str, Any]
    provenance: Mapping[str, Any]
    generated_at: str

    def to_dict(self) -> dict[str, Any]:
        return {
            "schema_version": self.schema_version,
            "kind": self.kind,
            "candidate_id": self.candidate_id,
            "source": dict(self.source),
            "knowledge": dict(self.knowledge),
            "governance": dict(self.governance),
            "provenance": dict(self.provenance),
            "generated_at": self.generated_at,
        }


@dataclass(frozen=True)
class MemoryDeliveryResult:
    candidate_id: str
    status: str
    transport: str
    destination_reference: str
    receipt_hash: str
    response: Mapping[str, Any]

    def to_dict(self) -> dict[str, Any]:
        return {
            "candidate_id": self.candidate_id,
            "status": self.status,
            "transport": self.transport,
            "destination_reference": self.destination_reference,
            "receipt_hash": self.receipt_hash,
            "response": dict(self.response),
        }


class MemoryTransport(Protocol):
    def deliver(self, candidate: Mapping[str, Any]) -> Mapping[str, Any]:
        """Deliver one governed memory candidate."""


class FileOutboxTransport:
    """Durably enqueue candidates for later Graphiti ingestion."""

    def __init__(self, outbox_dir: str | Path | None = None) -> None:
        self.outbox_dir = Path(outbox_dir) if outbox_dir else _MEMORY_OUTBOX_DIR
        self.outbox_dir.mkdir(parents=True, exist_ok=True)

    def deliver(self, candidate: Mapping[str, Any]) -> Mapping[str, Any]:
        candidate_id = str(candidate["candidate_id"])
        target = self.outbox_dir / f"{candidate_id}.json"
        payload = canonical_json(candidate)
        payload_hash = hashlib.sha256(payload).hexdigest()
        if target.exists():
            existing = target.read_bytes()
            existing_hash = hashlib.sha256(existing).hexdigest()
            if existing_hash != payload_hash:
                raise GraphitiAdapterError(
                    f"Candidate ID collision with different payload: {candidate_id}"
                )
            return {
                "status": "already_enqueued",
                "path": str(target),
                "payload_hash": payload_hash,
            }
        with tempfile.NamedTemporaryFile(
            mode="wb",
            dir=self.outbox_dir,
            prefix=f".{candidate_id}.",
            suffix=".tmp",
            delete=False,
        ) as handle:
            handle.write(payload)
            temporary = Path(handle.name)
        temporary.replace(target)
        return {
            "status": "enqueued",
            "path": str(target),
            "payload_hash": payload_hash,
        }


class HttpJsonTransport:
    """Submit governed candidates to an HTTPS JSON endpoint."""

    def __init__(
        self,
        endpoint: str,
        *,
        bearer_token: str | None = None,
        timeout_seconds: int = 20,
    ) -> None:
        if not endpoint.startswith("https://"):
            raise ValueError("Graphiti HTTP endpoint must use https://")
        self.endpoint = endpoint
        self.bearer_token = bearer_token
        self.timeout_seconds = timeout_seconds

    def deliver(self, candidate: Mapping[str, Any]) -> Mapping[str, Any]:
        headers = {
            "Content-Type": "application/json",
            "Accept": "application/json",
            "User-Agent": "l9-subagent-generated-data/1.0",
        }
        if self.bearer_token:
            headers["Authorization"] = f"Bearer {self.bearer_token}"
        request = Request(
            self.endpoint,
            data=canonical_json(candidate),
            headers=headers,
            method="POST",
        )
        try:
            with exchange(
                request,
                timeout=self.timeout_seconds,
                label="Graphiti HTTP endpoint",
            ) as response:
                body = response.read()
                status_code = response.status
        except HTTPError as exc:
            body = exc.read().decode("utf-8", errors="replace")
            try:
                parsed = json.loads(body)
            except json.JSONDecodeError:
                parsed = None
            if isinstance(parsed, Mapping) and str(parsed.get("status", "")).lower() in {
                "rejected",
                "denied",
                "quarantined",
            }:
                return {**dict(parsed), "http_status": exc.code}
            raise GraphitiAdapterError(
                f"Graphiti endpoint rejected candidate: HTTP {exc.code}: {body}"
            ) from exc
        except URLError as exc:
            raise GraphitiAdapterError(f"Graphiti endpoint unavailable: {exc}") from exc
        if not 200 <= status_code < 300:
            raise GraphitiAdapterError(f"Unexpected Graphiti status: {status_code}")
        if not body:
            return {"status": "accepted", "http_status": status_code}
        try:
            parsed = json.loads(body)
        except json.JSONDecodeError:
            parsed = {"raw_response": body.decode("utf-8", errors="replace")}
        if not isinstance(parsed, Mapping):
            parsed = {"response": parsed}
        return {"status": "accepted", "http_status": status_code, **dict(parsed)}


class CommandTransport:
    """Invoke an explicit Graphiti ingestion command with JSON on stdin."""

    def __init__(self, command: list[str], *, timeout_seconds: int = 30) -> None:
        if not command:
            raise ValueError("Graphiti command transport requires a command")
        self.command = command
        self.timeout_seconds = timeout_seconds

    def deliver(self, candidate: Mapping[str, Any]) -> Mapping[str, Any]:
        completed = subprocess.run(
            self.command,
            input=canonical_json(candidate),
            capture_output=True,
            timeout=self.timeout_seconds,
            check=False,
        )
        stdout = completed.stdout.decode("utf-8", errors="replace")
        stderr = completed.stderr.decode("utf-8", errors="replace")
        if not stdout.strip():
            response: Mapping[str, Any] = {
                "status": "accepted" if completed.returncode == 0 else "unknown"
            }
        else:
            try:
                parsed = json.loads(stdout)
            except json.JSONDecodeError:
                parsed = {
                    "status": "accepted" if completed.returncode == 0 else "unknown",
                    "stdout": stdout,
                }
            response = (
                parsed
                if isinstance(parsed, Mapping)
                else {
                    "status": "accepted" if completed.returncode == 0 else "unknown",
                    "response": parsed,
                }
            )
        response_status = str(response.get("status", "unknown")).lower()
        # "deferred" (MEM-G12) is a verdict, not a command failure: it passes
        # through to the caller whatever the exit code, as the refusals do.
        if completed.returncode != 0 and response_status not in {
            "rejected",
            "denied",
            "quarantined",
            "deferred",
        }:
            raise GraphitiAdapterError(
                f"Graphiti command failed: exit={completed.returncode}; stderr={stderr}"
            )
        return {
            **dict(response),
            "stderr": stderr,
            "exit_code": completed.returncode,
        }


class GraphitiMemoryAdapter:
    """Compile approved memory-route units into governed candidates."""

    STATUS_ALIASES = {
        "admitted": "accepted",
        "duplicate": "deduplicated",
        "already_exists": "deduplicated",
    }
    TERMINAL_STATUSES = {
        "accepted",
        "deduplicated",
        "enqueued",
        "already_enqueued",
        "merged",
        "contested",
        "quarantined",
        "rejected",
        "denied",
    }

    def __init__(self, transport: MemoryTransport) -> None:
        self.transport = transport

    def compile_candidate(
        self,
        *,
        harvested_unit: Mapping[str, Any],
        routing_decision: Mapping[str, Any],
        promotion_result: Mapping[str, Any],
        packet: Mapping[str, Any],
    ) -> MemoryCandidate:
        self._require_memory_promotion(
            harvested_unit=harvested_unit,
            routing_decision=routing_decision,
            promotion_result=promotion_result,
        )
        original = harvested_unit["original_unit"]
        identity = packet["identity"]
        provenance = packet["provenance"]
        unit_id = str(harvested_unit["unit_id"])
        route_decision_id = str(routing_decision["decision_id"])
        candidate_seed = {
            "unit_id": unit_id,
            "packet_id": packet["packet_id"],
            "route_decision_id": route_decision_id,
            "promotion_id": promotion_result["promotion_id"],
            "statement_hash": harvested_unit["statement_hash"],
        }
        candidate_hash = hashlib.sha256(canonical_json(candidate_seed)).hexdigest()
        freshness = original.get("freshness") if isinstance(original, Mapping) else None
        generated_at = str(
            packet.get("generated_at")
            or provenance.get("generated_at")
            or (freshness or {}).get("observed_at")
            or ""
        ).strip()
        if not generated_at:
            raise GraphitiAdapterError(
                "candidate generated_at must derive from stable packet provenance"
            )
        return MemoryCandidate(
            schema_version="1.0.0",
            kind="MemoryCandidate",
            candidate_id=f"memcand-{candidate_hash[:24]}",
            source={
                "campaign_id": identity["campaign_id"],
                "graph_id": identity["graph_id"],
                "action_id": identity["action_id"],
                "agent_id": identity["agent_id"],
                "role": identity["role"],
                "lease_id": identity["lease_id"],
                "repository": identity["repository"],
                "repository_class": identity["repository_class"],
                "base_sha": identity["base_sha"],
                "freshness_sha": identity["base_sha"],
                "visibility": original.get("visibility", "repository_local"),
                "packet_id": packet["packet_id"],
                "primary_artifact_id": packet["primary_result"]["artifact_id"],
            },
            knowledge={
                "unit_id": unit_id,
                "statement": original["statement"],
                "primary_class": original["primary_class"],
                "epistemic_status": original["epistemic_status"],
                "scope": original["scope"],
                "confidence": original["confidence"],
                "freshness": original["freshness"],
                "expected_reuse": original["expected_reuse"],
                "invalidation_conditions": original["invalidation_conditions"],
            },
            governance={
                "authority_class": "advisory",
                "route": "memory",
                "routing_decision_id": route_decision_id,
                "promotion_id": promotion_result["promotion_id"],
                "promotion_decision": promotion_result["decision"],
                "risk_class": promotion_result["risk_class"],
                "visibility": original.get("visibility", "repository_local"),
                "may_override_repository_state": False,
                "may_override_canonical_authority": False,
            },
            provenance={
                **dict(provenance),
                "source_agent_id": identity["agent_id"],
                "source_evidence": original["source_evidence"],
                "statement_hash": harvested_unit["statement_hash"],
                "packet_hash": packet.get("packet_hash"),
            },
            generated_at=generated_at,
        )

    def deliver(self, candidate: MemoryCandidate) -> MemoryDeliveryResult:
        response = self.transport.deliver(candidate.to_dict())
        raw_status = str(response.get("status", "unknown")).lower()
        response_status = self.STATUS_ALIASES.get(raw_status, raw_status)
        if response_status not in self.TERMINAL_STATUSES:
            raise GraphitiAdapterError(
                f"Graphiti transport returned unsupported status: {raw_status!r}"
            )
        destination_reference = str(
            response.get(
                "record_id",
                response.get(
                    "memory_id",
                    response.get(
                        "write_receipt_id",
                        response.get(
                            "path",
                            response.get("candidate_id", candidate.candidate_id),
                        ),
                    ),
                ),
            )
        )
        normalized_response = {
            **dict(response),
            "destination_status": raw_status,
            "status": response_status,
        }
        receipt_payload = {
            "candidate_id": candidate.candidate_id,
            "status": response_status,
            "destination_reference": destination_reference,
            "response": normalized_response,
        }
        receipt_hash = hashlib.sha256(canonical_json(receipt_payload)).hexdigest()
        return MemoryDeliveryResult(
            candidate_id=candidate.candidate_id,
            status=response_status,
            transport=type(self.transport).__name__,
            destination_reference=destination_reference,
            receipt_hash=receipt_hash,
            response=normalized_response,
        )

    @staticmethod
    def _require_memory_promotion(
        *,
        harvested_unit: Mapping[str, Any],
        routing_decision: Mapping[str, Any],
        promotion_result: Mapping[str, Any],
    ) -> None:
        unit_id = str(harvested_unit.get("unit_id"))
        if routing_decision.get("unit_id") != unit_id:
            raise GraphitiAdapterError("Routing decision unit does not match harvested unit")
        if promotion_result.get("unit_id") != unit_id:
            raise GraphitiAdapterError("Promotion result unit does not match harvested unit")
        if routing_decision.get("route") != "memory":
            raise GraphitiAdapterError("Graphiti adapter only accepts memory route decisions")
        if routing_decision.get("status") != "eligible":
            raise GraphitiAdapterError("Graphiti adapter requires an eligible route decision")
        if promotion_result.get("decision") != "promote":
            raise GraphitiAdapterError("Graphiti adapter requires a promote decision")


def canonical_json(value: Mapping[str, Any]) -> bytes:
    return json.dumps(
        value,
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=False,
    ).encode("utf-8")


def select_transport(
    *,
    endpoint: str | None = None,
    token: str | None = None,
    command: list[str] | None = None,
    timeout_seconds: int = 20,
) -> MemoryTransport:
    if endpoint:
        return HttpJsonTransport(
            endpoint,
            bearer_token=(token or os.environ.get("L9_GRAPHITI_MEMORY_TOKEN")),
            timeout_seconds=timeout_seconds,
        )
    if command:
        return CommandTransport(command, timeout_seconds=timeout_seconds)
    return FileOutboxTransport()


def main(argv: list[str] | None = None) -> int:
    raise SystemExit("graphiti_memory file-path CLI is disabled; use GraphitiMemoryAdapter APIs")


if __name__ == "__main__":
    raise SystemExit(main())
