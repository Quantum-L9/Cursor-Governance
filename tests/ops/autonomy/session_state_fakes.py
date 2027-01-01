"""An in-process l9-state for the session tests: records, journal and claims that lapse."""

from __future__ import annotations

import hashlib
import json
import threading
from datetime import UTC, datetime, timedelta
from typing import Any


class FakeState:
    """get / create / transition / claim / renew / release / events, with State's fencing rules.

    A claim placed in ``claims`` by a test without ``expires_at`` does not lapse.
    """

    def __init__(self) -> None:
        self.records: dict[tuple[str, str], dict[str, Any]] = {}
        self.journal: dict[str, list[str]] = {}
        self.claims: dict[tuple[str, str], dict[str, Any]] = {}
        self.fences: dict[tuple[str, str], int] = {}
        self.calls: list[str] = []
        self.principal = "quantum-l9"
        self.lock = threading.Lock()
        self.down = False

    def _commit(self, key: tuple[str, str], payload: dict[str, Any]) -> dict[str, Any]:
        revision = self.records[key]["ref"]["revision"] + 1 if key in self.records else 0
        digest = hashlib.sha256(json.dumps(payload, sort_keys=True).encode()).hexdigest()
        ref = {
            "scope_ref": key[0],
            "object_id": key[1],
            "revision": revision,
            "state_digest": digest,
        }
        self.records[key] = {"ref": ref, "payload": json.loads(json.dumps(payload))}
        self.journal.setdefault(key[0], []).append(key[1])
        return {"status": "committed", "state_ref": ref}

    @staticmethod
    def _live(claim: dict[str, Any] | None) -> bool:
        if claim is None:
            return False
        until = claim.get("expires_at")
        return until is None or datetime.fromisoformat(until) > datetime.now(tz=UTC)

    def _refused(self, claim: dict[str, Any] | None, request: dict[str, Any]) -> str:
        """Why State does not take the claim a request names, or ``""``."""
        if claim is None:
            return "CLAIM_NOT_FOUND"
        if any(request.get(k) != claim[k] for k in ("claim_id", "fencing_token")):
            return "CLAIM_STALE_FENCE"
        return "" if self._live(claim) else "CLAIM_EXPIRED"

    def call(self, action: str, request: dict[str, Any]) -> dict[str, Any]:
        with self.lock:
            if self.down:
                raise ConnectionError("State is down")
            self.calls.append(action)
            return self._call(action, request)

    def _call(self, action: str, request: dict[str, Any]) -> dict[str, Any]:
        if action == "state.events":
            return {
                "status": "ok",
                "events": [
                    {"state_ref": {"object_id": oid}}
                    for oid in self.journal.get(request["scope_ref"], [])
                ],
                "coverage": "complete",
                "next_cursor": "c",
            }
        key = (request["scope_ref"], request["object_id"])
        found, claim = self.records.get(key), self.claims.get(key)
        if action == "state.get":
            if found is None:
                return {"status": "failed", "code": "OBJECT_NOT_FOUND"}
            return {"status": "found", "state_ref": found["ref"], "payload": found["payload"]}
        if action == "state.create":
            if found is not None:
                return {"status": "conflict", "reason_codes": ["OBJECT_ALREADY_EXISTS"]}
            return self._commit(key, request["payload"])
        if action == "state.transition":
            assert found is not None
            if request.get("claim_id") is None:
                why = "CLAIM_REQUIRED" if self._live(claim) else ""
            else:
                why = self._refused(claim, request)
            if why:
                return {"status": "conflict", "reason_codes": [why]}
            if request["expected_revision"] != found["ref"]["revision"]:
                return {"status": "conflict", "reason_codes": ["REVISION_CONFLICT"]}
            return self._commit(key, request["payload"])
        if action == "state.claim":
            if found is None:
                return {"status": "conflict", "reason_codes": ["OBJECT_NOT_FOUND"]}
            if request["expected_revision"] != found["ref"]["revision"]:
                return {"status": "conflict", "reason_codes": ["REVISION_CONFLICT"]}
            if self._live(claim):
                return {"status": "conflict", "reason_codes": ["CLAIM_ACTIVE"]}
            self.fences[key] = self.fences.get(key, 0) + 1
            self.claims[key] = {"claim_id": f"claim-{len(self.calls)}"}
            self.claims[key]["fencing_token"] = self.fences[key]
            self.claims[key]["expires_at"] = self._until(request)
            return {"status": "claimed", **self.claims[key]}
        if action == "state.renew":
            why = self._refused(claim, request)
            if why:
                return {"status": "conflict", "reason_codes": [why]}
            self.claims[key]["expires_at"] = self._until(request)
            return {"status": "renewed", **self.claims[key]}
        if action == "state.release":
            why = self._refused(claim, request)
            if why:
                return {"status": "conflict", "reason_codes": [why]}
            self.claims.pop(key)
            return {"status": "released"}
        raise AssertionError(action)

    @staticmethod
    def _until(request: dict[str, Any]) -> str:
        end = datetime.now(tz=UTC) + timedelta(seconds=request["ttl_seconds"])
        return end.isoformat()

    def session(self, session_id: str) -> dict[str, Any]:
        return self.records[(f"l9.session/{session_id}", "session")]["payload"]

    def edit(self, session_id: str, **changes: Any) -> None:
        """What time or another machine did to a record."""
        self.records[(f"l9.session/{session_id}", "session")]["payload"].update(changes)
