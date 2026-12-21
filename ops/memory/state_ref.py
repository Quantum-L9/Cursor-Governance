"""A State revision as a Memory evidence locator (State–Memory Integration, M3).

Knowledge that arose from a State-backed campaign cites the exact State revision
it came from. Memory holds the citation, never the State payload. The citation
travels in the existing ``source_id`` of ``l9.agent_memory_write.v3``. This
module adds no field, store or API.

Locator::

    state:<scope_ref>|<object_id>@<revision>#<state_digest>

``(scope_ref, object_id, revision, state_digest)`` identifies one revision
losslessly. l9-state's ``state_digest`` is sha256 over the JCS form of
``{schema_ref, schema_digest, lifecycle, payload}`` (l9-state
``src/l9_state/digests.py``), so the schema and lifecycle are bound by the digest
and need no separate field. ``object_id`` matches State's identifier pattern,
which excludes ``|``, ``@`` and ``#``, so the locator parses from the right even
when ``scope_ref`` contains them.

A locator longer than ``source_id`` allows is refused. It is never truncated:
a truncated digest or identity would point at nothing or at the wrong revision.

Native evidence (pull requests, heads, checks) is reachable from the cited
revision itself: the lane aggregate records them. So one exact State revision
gives an authorized reader both the work context and its native artifacts.

Resolution reads that one revision through the caller's existing State port.
It never broadens authority: a reader without scope access gets FORBIDDEN and no
payload. It is a read, not a substitute for State: an unavailable State is
reported UNAVAILABLE and nothing falls back to Memory.
"""

from __future__ import annotations

import re
from collections.abc import Mapping
from dataclasses import dataclass
from enum import StrEnum
from typing import Any, Protocol

PREFIX = "state:"
#: ``source_id`` bound of l9.agent_memory_write.v3 (schema maxLength).
SOURCE_ID_MAX = 300
#: l9-state ``models.IDENT`` and ``models.HEX64``.
IDENT_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._:-]*$")
HEX64_RE = re.compile(r"^[a-f0-9]{64}$")
SCOPE_REF_MAX = 512
OBJECT_ID_MAX = 200
CONTRACT_VERSION = "1.0"


class StateRefError(ValueError):
    """The StateRef cannot be cited faithfully."""


@dataclass(frozen=True)
class StateRevision:
    """One exact State revision: the part of a StateRef a citation needs."""

    scope_ref: str
    object_id: str
    revision: int
    state_digest: str

    def __post_init__(self) -> None:
        if (
            not isinstance(self.scope_ref, str)
            or not self.scope_ref.strip()
            or len(self.scope_ref) > SCOPE_REF_MAX
            or any(ch in self.scope_ref for ch in "\r\n")
        ):
            raise StateRefError("scope_ref must be 1-512 characters on one line")
        if (
            not isinstance(self.object_id, str)
            or len(self.object_id) > OBJECT_ID_MAX
            or not IDENT_RE.match(self.object_id)
        ):
            raise StateRefError(f"object_id {self.object_id!r} is not a State identifier")
        if (
            isinstance(self.revision, bool)
            or not isinstance(self.revision, int)
            or self.revision < 0
        ):
            raise StateRefError("revision must be a non-negative integer")
        if not isinstance(self.state_digest, str) or not HEX64_RE.match(self.state_digest):
            raise StateRefError("state_digest must be 64 lowercase hex characters")

    @classmethod
    def from_state_ref(cls, state_ref: Mapping[str, Any]) -> StateRevision:
        """From a StateRef as the State client returns it (extra keys ignored)."""

        try:
            return cls(
                scope_ref=state_ref["scope_ref"],
                object_id=state_ref["object_id"],
                revision=state_ref["revision"],
                state_digest=state_ref["state_digest"],
            )
        except KeyError as exc:
            raise StateRefError(f"StateRef is missing {exc.args[0]}") from exc

    def locator(self) -> str:
        """The ``source_id`` text; refused, never truncated, when too long."""

        text = f"{PREFIX}{self.scope_ref}|{self.object_id}@{self.revision}#{self.state_digest}"
        if len(text) > SOURCE_ID_MAX:
            raise StateRefError(
                f"StateRef locator is {len(text)} characters; source_id holds at most "
                f"{SOURCE_ID_MAX}. It is not truncated: shorten nothing, cite the revision "
                "another way or route a contract change to the Memory owner"
            )
        return text


def is_locator(text: str) -> bool:
    return isinstance(text, str) and text.startswith(PREFIX)


def parse(text: str) -> StateRevision:
    """Inverse of :meth:`StateRevision.locator`."""

    if not is_locator(text):
        raise StateRefError("not a State locator")
    body = text[len(PREFIX) :]
    scope_ref, sep, tail = body.rpartition("|")
    if not sep:
        raise StateRefError("State locator has no object")
    object_id, sep, rest = tail.partition("@")
    revision, sep2, digest = rest.partition("#")
    if not sep or not sep2 or not revision.isdigit():
        raise StateRefError("State locator must read scope|object@revision#digest")
    return StateRevision(scope_ref, object_id, int(revision), digest)


class Resolution(StrEnum):
    RESOLVED = "resolved"  # the revision exists and its digest matches
    ERASED = "erased"  # the revision exists and matches; its payload is scrubbed
    DIGEST_MISMATCH = "digest_mismatch"  # the revision exists with a different digest
    NOT_FOUND = "not_found"  # no such revision is retained
    FORBIDDEN = "forbidden"  # the reader has no access to the scope
    UNAVAILABLE = "unavailable"  # State could not be read
    UNKNOWN = "unknown"  # State answered with something else


class StatePort(Protocol):
    """The State transport the caller already holds (``cto_state_backend``)."""

    def call(self, action: str, request: dict[str, Any]) -> dict[str, Any]: ...


@dataclass(frozen=True)
class ResolutionResult:
    outcome: Resolution
    revision: StateRevision
    lifecycle: str | None = None
    detail: str = ""


def resolve(port: StatePort, revision: StateRevision) -> ResolutionResult:
    """Read the cited revision and check its digest. The payload is not returned."""

    request = {
        "contract_version": CONTRACT_VERSION,
        "object_id": revision.object_id,
        "scope_ref": revision.scope_ref,
        "revision": revision.revision,
    }
    try:
        result = port.call("state.get", request)
    except Exception as exc:  # noqa: BLE001 - any transport failure is UNAVAILABLE
        return ResolutionResult(Resolution.UNAVAILABLE, revision, detail=type(exc).__name__)
    if not isinstance(result, Mapping):
        return ResolutionResult(Resolution.UNKNOWN, revision, detail="non-mapping result")
    if result.get("status") == "failed":
        code = str(result.get("code") or "")
        outcome = {
            "OBJECT_NOT_FOUND": Resolution.NOT_FOUND,
            "SCOPE_FORBIDDEN": Resolution.FORBIDDEN,
        }.get(code, Resolution.UNKNOWN)
        return ResolutionResult(outcome, revision, detail=code)
    state_ref = result.get("state_ref")
    if not isinstance(state_ref, Mapping):
        return ResolutionResult(Resolution.UNKNOWN, revision, detail="no state_ref")
    lifecycle = state_ref.get("lifecycle")
    if (
        state_ref.get("revision") != revision.revision
        or state_ref.get("state_digest") != revision.state_digest
    ):
        return ResolutionResult(Resolution.DIGEST_MISMATCH, revision, lifecycle=lifecycle)
    if result.get("payload_status") == "erased":
        return ResolutionResult(Resolution.ERASED, revision, lifecycle=lifecycle)
    return ResolutionResult(Resolution.RESOLVED, revision, lifecycle=lifecycle)
