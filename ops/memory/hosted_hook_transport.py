"""The hosted hook carrier's transport: one record, one MCP call, as the hook principal.

``ops/memory/hook_carrier.py`` decides *whether* the hook lane is ``hosted``;
this module carries one envelope-admitted record to the hosted
``MemoryService`` when it is (CANONICAL_LAW §8.11 as amended 2026-11-17,
ADR-0055). It is the one module on the memory path allowed to open a network
connection, and only to two places, both learned at runtime:

- the Memory MCP endpoint — ``resource.identifier`` of
  ``ops/config/memory-auth0-onboarding.yaml``, which is also the token
  audience (the module names no host);
- the Auth0 issuer's token endpoint — from the onboarding ``issuer`` when it
  is bound, otherwise from the resource's RFC 9728 protected-resource metadata
  (``authorization_servers``), then that issuer's OIDC discovery document.
  The token endpoint must sit on the issuer's own host; the client secret is
  sent nowhere else.

Every URL is HTTPS, every exchange goes through ``ops/lib/safe_https.py``
(verified TLS 1.2+, no redirects, one host per request). The access token is a
client-credentials grant for the hook application (``l9-memory-hooks``),
requested only when a record is actually sent and cached in this process only
(CANONICAL_LAW §8.12 item 3); a refused request is not repeated in the same
process; neither it nor the credential pair is printed,
logged, returned, or written anywhere.

Per record: one MCP ``initialize``, the ``notifications/initialized`` the
lifecycle requires before any request, and one ``tools/call`` naming the tool
the hosted service binds for a *hook principal* (:data:`HOSTED_TOOLS`,
l9-graphiti-memory ``docs/REMOTE_MCP_CONTRACT.md`` §2b): ``write`` goes to
``memory.ingest``, never ``memory.write_agent``. The relay outbox
(``ops/memory/relay.py`` ``CONNECTOR_TOOLS``) keeps ``memory.write_agent``
because an agent carries those entries and writes as itself; this module
writes as ``l9-memory-hooks``, whose envelope admits the hook tools only. The
result is exactly one of three things:

``ok``
    The service answered with a receipt whose id is a UUID. Only this may be
    reported ``OK`` by the caller.
``refused``
    The service's verdict — an MCP tool error, a JSON-RPC error answering the
    ``tools/call``, HTTP 403, or a receipt whose status is ``rejected`` /
    ``quarantined`` / ``failed``. Never rerouted through another door.
``unavailable``
    Not a verdict — network error, 5xx, 401, any other 4xx but 403 (session or
    protocol, before a tool ran), a JSON-RPC error answering ``initialize``,
    token or discovery failure, an unreadable response, or a missing receipt.
    The caller parks the record in the relay outbox with this reason;
    idempotency keys and candidate ids make the later retry converge.

Reads (CG-HOOK-HOSTED-READ): ``hydrate`` and ``search`` go to ``memory.hydrate``
and ``memory.search`` through :meth:`HostedHookTransport.read`, with the same
session lifecycle and token. A read is answered now or not at all: it is never
queued, batched, flushed or relayed, and a hosted read failure is the outcome,
never a silent local answer.
"""

from __future__ import annotations

import contextlib
import fcntl
import hashlib
import json
import os
import sys
import time
import urllib.error
import urllib.request
import uuid
from collections.abc import Callable, Iterator, Mapping, Sequence
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any
from urllib.parse import urlencode, urlparse

from ops.memory.hook_carrier import HOOK_CLIENT_ID, HOOK_CLIENT_SECRET, bind_credential

TRANSPORT = "hosted-mcp"
PROTOCOL_VERSION = "2025-06-18"
CLIENT_INFO = {"name": "l9-cursor-governance-hook-carrier", "version": "1"}
DEFAULT_TIMEOUT = 10.0
#: Most characters of the issuer's ``error_description`` kept in a refused
#: token request's reason (MEM-HOOK-DIAG): enough to name the cause.
TOKEN_REFUSAL_DESCRIPTION_LIMIT = 160
#: Seconds shaved off ``expires_in`` so a token is never presented at its edge.
TOKEN_SKEW = 60.0
#: Statuses a receipt can carry that are the service's verdict, not a fault.
#: They decide REFUSED only; what counts as committed is the per-operation
#: allowlist ``relay.settled_statuses`` (MEM-G3). A status in neither set is
#: not a settlement: the record stays owed.
REFUSED_STATUSES = frozenset({"rejected", "quarantined", "failed"})
#: At most this many owed entries per drain: a Stop hook has a time budget.
DRAIN_LIMIT = 25

#: Bounded batching of hook records (CTO HOOK-TOKEN option 1). A hosted write
#: from a hook surface whose envelope cannot ``close`` is queued, not sent, and
#: the queue is flushed through one token at the session close, or earlier when
#: it holds :data:`FLUSH_RECORDS` records or its oldest record is
#: :data:`FLUSH_AGE_S` old. A flush outside a close is attempted at most once
#: per :data:`FLUSH_AGE_S` per workspace, so an entry the service keeps failing
#: cannot spend a token on every turn.
FLUSH_RECORDS = 20
FLUSH_AGE_S = 900.0
BATCH_REASON = "batched until the session close (flushed at 15 min or 20 records)"
#: Beside the relay directory, under the workspace's ``.l9/memory``: the time of
#: the last flush attempt and its lock. A timestamp only, never a credential.
FLUSH_STATE_NAME = "hosted-flush.json"
FLUSH_LOCK_NAME = "hosted-flush.lock"

#: Hook-lane operation -> the tool the hosted service binds for a hook
#: principal (REMOTE_MCP_CONTRACT §2b). Deliberately not the relay's
#: ``CONNECTOR_TOOLS``: ``memory.write_agent`` is the agent lane and is never
#: called as the hook principal.
HOSTED_TOOLS: Mapping[str, str] = {
    "write": "memory.ingest",
    "ingest_candidate": "memory.ingest_governed_candidate",
    "close": "memory.close",
    "hydrate": "memory.hydrate",
    "search": "memory.search",
}
#: Read operations (CG-HOOK-HOSTED-READ). They are carried by
#: :meth:`HostedHookTransport.read` only: a read is answered now or not at all,
#: so it is never queued, batched, flushed or relayed, and :meth:`call` (the
#: record path the drain uses) refuses them.
READ_OPERATIONS = frozenset({"hydrate", "search"})
#: ``memory.hydrate`` / ``memory.search`` input properties and required fields,
#: exactly as the bound ``l9_graphite_memory`` 3.4.x ``mcp_tools`` declares
#: them (``_object_schema`` sets ``additionalProperties: false``). An argument
#: outside the set is refused here, before any token is requested.
HYDRATE_FIELDS = frozenset(
    {
        "task",
        "namespaces",
        "entities",
        "topics",
        "memory_classes",
        "token_budget",
        "max_records",
        "tags",
        "author",
        "recorded_after",
        "idempotency_key",
        "sections",
        "deadline_ms",
        # Memory ADR-111 read selectors (3.4.10, mcp_tools._repository_read_properties).
        "repository",
        "prefer_repository",
    }
)
SEARCH_FIELDS = frozenset(
    {
        "query",
        "namespaces",
        "memory_classes",
        "valid_at",
        "recorded_before",
        "include_superseded",
        "include_archived",
        "min_confidence",
        "limit",
        "tags",
        "author",
        "recorded_after",
        "idempotency_key",
        "as_of",
        # Memory ADR-111 read selectors (3.4.10, mcp_tools._repository_read_properties).
        "repository",
        "prefer_repository",
    }
)
READ_FIELDS: Mapping[str, tuple[frozenset[str], tuple[str, ...]]] = {
    # From 3.4.10 ``namespaces`` is optional (Memory ADR-111): a read naming none
    # covers the organization namespace and the caller's read grants.
    "hydrate": (HYDRATE_FIELDS, ("task",)),
    "search": (SEARCH_FIELDS, ("query",)),
}
#: ``memory.ingest`` input properties (the shared ``MemoryWriteRequest`` shape
#: of the bound ``l9_graphite_memory`` release, ``mcp_tools._write_properties``)
#: and the two it requires. An argument outside this set is refused here rather
#: than dropped: a record is sent whole or not at all.
INGEST_FIELDS = frozenset(
    {
        "namespace",
        "repository",
        "content",
        "memory_class",
        "subject",
        "predicate",
        "object",
        "source_id",
        "idempotency_key",
        "valid_from",
        "valid_to",
        "confidence",
        "source_trust",
        "consent",
        "evidence",
        "numeric_declarations",
        "tags",
        "supersedes",
        "references",
        "dry_run",
    }
)
INGEST_REQUIRED = ("namespace", "content", "repository")
#: ``memory.close`` requires ``repository`` too (Memory ADR-111): provenance.repository is
#: required on every hook-lane write, because one organization namespace holds every repository.
CLOSE_REQUIRED = ("namespace", "summary", "repository")

VERDICT_OK = "ok"
VERDICT_REFUSED = "refused"
VERDICT_UNAVAILABLE = "unavailable"

_LIB_DIR = Path(__file__).resolve().parents[1] / "lib"
_REASON_LIMIT = 500

#: In-process caches only. Keyed by digests, never by a credential.
_TOKENS: dict[str, tuple[str, float]] = {}
_TOKEN_ENDPOINTS: dict[str, tuple[str, str]] = {}
#: Token requests the issuer refused in this process, by the same digest key.
#: A refusal (an exhausted M2M quota, a revoked client) does not clear within a
#: hook's lifetime, so the process does not ask again for every root or record:
#: each repeat would be another issuer round trip for the same answer. The
#: value is the clipped refusal reason, never a credential.
_TOKEN_REFUSALS: dict[str, str] = {}


class HostedUnavailable(Exception):
    """The record did not reach a verdict; the message is safe to store."""


class HostedRefused(Exception):
    """The hosted service refused the record; the message quotes its reason."""

    #: The server's error type when it named one (``AuthorizationError``), else ``None``.
    error_type: str | None = None


class HostedUnauthorized(HostedRefused):
    """The principal may not use the namespace it named (JSON-RPC ``-32010``).

    The Memory server's ``AuthorizationError``. Not a validation failure: the grant, not
    the request's shape, refused it (Memory ADR-111 decision e).
    """

    error_type = "AuthorizationError"


#: JSON-RPC code of the Memory server's ``AuthorizationError``.
AUTHORIZATION_ERROR_CODE = -32010


def _is_authorization_error(error: object) -> bool:
    if not isinstance(error, dict):
        return False
    data = error.get("data")
    named = data.get("type") if isinstance(data, dict) else None
    return error.get("code") == AUTHORIZATION_ERROR_CODE or named == "AuthorizationError"


@dataclass(frozen=True)
class HttpReply:
    status: int
    headers: Mapping[str, str]
    body: bytes


#: ``http(method, url, headers, body, timeout) -> HttpReply``. Raises
#: :class:`HostedUnavailable` when no HTTP answer was received at all.
Http = Callable[[str, str, Mapping[str, str], bytes | None, float], HttpReply]


@dataclass(frozen=True)
class HostedResult:
    verdict: str
    tool: str
    payload: dict[str, Any] | None = None
    receipt_id: str | None = None
    reason: str | None = None
    latency_ms: int = 0
    #: The settled status an OK result carried (``relay.settled_statuses``).
    status: str | None = None
    #: The server's error type on a refusal (``AuthorizationError`` for ``-32010``).
    error_type: str | None = None

    @property
    def ok(self) -> bool:
        return self.verdict == VERDICT_OK

    @property
    def refused(self) -> bool:
        return self.verdict == VERDICT_REFUSED

    @property
    def unavailable(self) -> bool:
        return self.verdict == VERDICT_UNAVAILABLE


def reset_caches() -> None:
    """Test hook: forget cached tokens and discovered endpoints."""

    _TOKENS.clear()
    _TOKEN_ENDPOINTS.clear()
    _TOKEN_REFUSALS.clear()


def _clip(text: object) -> str:
    return str(text).strip()[:_REASON_LIMIT]


def _host(url: str) -> str:
    return (urlparse(url).hostname or "").lower()


def _require_https(url: object, label: str) -> str:
    text = str(url or "").strip()
    parsed = urlparse(text)
    if parsed.scheme != "https" or not parsed.hostname or parsed.username or parsed.password:
        raise HostedUnavailable(f"{label} is not an https URL without userinfo")
    return text


def _default_http(
    method: str, url: str, headers: Mapping[str, str], body: bytes | None, timeout: float
) -> HttpReply:
    if str(_LIB_DIR) not in sys.path:
        sys.path.insert(0, str(_LIB_DIR))
    import safe_https  # noqa: PLC0415 - ops/lib is not a package

    request = urllib.request.Request(url, data=body, method=method, headers=dict(headers))
    host = _host(url)
    try:
        response = safe_https.https_exchange(
            request, timeout=timeout, allowed_hosts=frozenset({host}), label="hosted memory"
        )
        return HttpReply(
            response.status,
            {k.lower(): v for k, v in response.headers.items()},
            response.read(),
        )
    except urllib.error.HTTPError as exc:
        headers_in = exc.headers.items() if exc.headers is not None else ()
        return HttpReply(exc.code, {k.lower(): v for k, v in headers_in}, exc.read() or b"")
    except (urllib.error.URLError, OSError, ValueError) as exc:
        raise HostedUnavailable(f"{type(exc).__name__} reaching {host}") from exc


def _json_body(reply: HttpReply, label: str) -> dict[str, Any]:
    try:
        decoded = json.loads(reply.body.decode("utf-8"))
    except (UnicodeDecodeError, ValueError) as exc:
        raise HostedUnavailable(f"{label}: unreadable JSON (HTTP {reply.status})") from exc
    if not isinstance(decoded, dict):
        raise HostedUnavailable(f"{label}: response is not a JSON object")
    return decoded


def _rpc_messages(reply: HttpReply) -> list[dict[str, Any]]:
    """JSON-RPC messages in a Streamable HTTP reply (``application/json`` or SSE)."""

    content_type = str(reply.headers.get("content-type", "")).lower()
    text = reply.body.decode("utf-8", errors="replace")
    if "text/event-stream" in content_type:
        messages: list[dict[str, Any]] = []
        data: list[str] = []
        for line in [*text.splitlines(), ""]:
            if line.startswith("data:"):
                data.append(line[5:].lstrip())
            elif not line.strip() and data:
                try:
                    decoded = json.loads("\n".join(data))
                except ValueError:
                    decoded = None
                data = []
                if isinstance(decoded, dict):
                    messages.append(decoded)
        return messages
    try:
        decoded = json.loads(text)
    except ValueError:
        return []
    if isinstance(decoded, dict):
        return [decoded]
    if isinstance(decoded, list):
        return [item for item in decoded if isinstance(item, dict)]
    return []


def _rpc_error_text(error: object) -> str:
    if isinstance(error, dict):
        return _clip(f"JSON-RPC error {error.get('code')}: {error.get('message')}")
    return _clip(f"JSON-RPC error: {error}")


def _tool_payload(result: Mapping[str, Any]) -> dict[str, Any]:
    """The receipt object inside an MCP ``tools/call`` result."""

    structured = result.get("structuredContent")
    if isinstance(structured, dict):
        inner = structured.get("result")
        if len(structured) == 1 and isinstance(inner, dict):
            return inner
        return structured
    for item in result.get("content") or ():
        if isinstance(item, dict) and item.get("type") == "text":
            try:
                decoded = json.loads(str(item.get("text") or ""))
            except ValueError:
                continue
            if isinstance(decoded, dict):
                return decoded
    raise HostedUnavailable("tools/call result carries no readable receipt")


def refusal_reason(payload: Mapping[str, Any], status: str) -> str:
    """Why the hosted service refused a record, in its own words (MC-A488).

    A refused receipt names its cause in ``reason`` or ``error`` when it has
    one. A close refused by namespace authorization has neither: memory's
    ``CloseReceipt`` carries no ``reason`` field, and the denial ("namespace
    did not match any write grant (…)") sits only in ``authorization.reasons``
    (l9-graphite-memory 3.4.10 ``authz/policy.py``, ``contracts/receipts.py``).
    A candidate's ``reason`` is the generic "write rejected". So the
    authorization reasons are appended whenever the receipt carries them;
    without either, the status itself is the only evidence and says so.
    """

    stated = payload.get("reason") or payload.get("error")
    authorization = payload.get("authorization")
    reasons = authorization.get("reasons") if isinstance(authorization, Mapping) else None
    denials = (
        [str(item) for item in reasons if str(item).strip()]
        if isinstance(reasons, (list, tuple))
        else []
    )
    parts = [str(stated)] if stated else []
    if denials:
        parts.append("authorization: " + "; ".join(denials))
    return " — ".join(parts) or f"receipt status {status} (the service gave no reason)"


def _tool_error_text(result: Mapping[str, Any]) -> str:
    parts = [
        str(item.get("text") or "")
        for item in result.get("content") or ()
        if isinstance(item, dict) and item.get("type") == "text"
    ]
    return _clip(" ".join(part for part in parts if part) or "tool reported isError")


def without_supersedes(operation: str, arguments: Mapping[str, Any]) -> dict[str, Any]:
    """``arguments`` with any ``supersedes`` request removed (CANONICAL_LAW MEMORY_ON_V1 item 4).

    A hook-lane record never asks memory to supersede (ADR-109 Option A): the
    hosted store refused every second continuation that named its predecessor.
    This also cleans records parked in the relay outbox before the rule, so a
    drain never re-sends one. Supersession is MAINTAIN's, never a hook's.
    """

    shaped = dict(arguments)
    if operation == "write":
        shaped.pop("supersedes", None)
    elif operation == "ingest_candidate" and isinstance(shaped.get("candidate"), Mapping):
        candidate = dict(shaped["candidate"])
        candidate.pop("supersedes", None)
        shaped["candidate"] = candidate
    return shaped


def hosted_arguments(operation: str, arguments: Mapping[str, Any]) -> dict[str, Any]:
    """The ``tools/call`` arguments for ``operation`` in its hosted tool's shape.

    ``write`` must fit ``memory.ingest``: both required fields present and no
    field the tool does not declare. The other operations pass through, since
    their relay arguments are already their hosted tool's arguments. A record
    that does not fit is refused, not parked: the check is deterministic, so a
    retry would fail identically and stall the drain behind it. A record never
    carries ``supersedes`` (:func:`without_supersedes`).
    """

    shaped = without_supersedes(operation, arguments)
    if operation in READ_FIELDS:
        declared, required = READ_FIELDS[operation]
        tool = HOSTED_TOOLS[operation]
        unknown = sorted(set(shaped) - declared)
        if unknown:
            raise HostedRefused(f"{operation} arguments not declared by {tool}: {unknown}")
        missing = [name for name in required if not shaped.get(name)]
        if missing:
            raise HostedRefused(f"{operation} arguments missing {tool} fields: {missing}")
        return shaped
    if operation == "close":
        missing = [name for name in CLOSE_REQUIRED if not shaped.get(name)]
        if missing:
            raise HostedRefused(f"close arguments missing memory.close fields: {missing}")
        return shaped
    if operation != "write":
        return shaped
    unknown = sorted(set(shaped) - INGEST_FIELDS)
    if unknown:
        raise HostedRefused(f"write arguments not declared by memory.ingest: {unknown}")
    missing = [name for name in INGEST_REQUIRED if not shaped.get(name)]
    if missing:
        raise HostedRefused(f"write arguments missing memory.ingest fields: {missing}")
    return shaped


def receipt_id_of(payload: Mapping[str, Any]) -> str | None:
    """The receipt's UUID (``receipt_id``, else ``write_receipt_id``), or ``None``."""

    for key in ("receipt_id", "write_receipt_id"):
        value = payload.get(key)
        if value is None:
            continue
        try:
            return str(uuid.UUID(str(value).strip()))
        except ValueError:
            continue
    return None


class HostedHookTransport:
    """Sends one hook-lane record to the hosted Memory MCP endpoint."""

    def __init__(
        self,
        env: Mapping[str, str] | None = None,
        *,
        http: Http | None = None,
        onboarding: Mapping[str, Any] | None = None,
        credential: Callable[[str], str | None] | None = None,
        timeout: float = DEFAULT_TIMEOUT,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        self._env = env
        self._http = http or _default_http
        self._onboarding = onboarding
        self._credential = credential or (lambda name: bind_credential(name, env))
        self._timeout = timeout
        self._clock = clock

    # -- configuration --------------------------------------------------------
    def _document(self) -> Mapping[str, Any]:
        if self._onboarding is None:
            from ops.memory.auth0_native_oauth import load_onboarding  # noqa: PLC0415

            try:
                self._onboarding = load_onboarding()
            except (OSError, ValueError) as exc:
                raise HostedUnavailable(f"onboarding unreadable: {type(exc).__name__}") from exc
        return self._onboarding

    def resource(self) -> str:
        """The Memory MCP endpoint, which is also the token audience."""

        resource = (self._document().get("resource") or {}).get("identifier")
        return _require_https(resource, "onboarding resource.identifier")

    def _onboarding_issuer(self) -> str | None:
        issuer = self._document().get("issuer") or {}
        url = str(issuer.get("issuer_url") or "").strip()
        domain = str(issuer.get("domain") or "").strip()
        if url:
            return _require_https(url, "onboarding issuer.issuer_url")
        if domain:
            return _require_https(f"https://{domain}/", "onboarding issuer.domain")
        return None

    # -- HTTP -----------------------------------------------------------------
    def _get_json(self, url: str, label: str) -> dict[str, Any] | None:
        """A discovery document, or ``None`` on 404 (so the next candidate is tried)."""

        reply = self._http("GET", url, {"Accept": "application/json"}, None, self._timeout)
        if reply.status == 404:
            return None
        if reply.status != 200:
            raise HostedUnavailable(f"{label}: HTTP {reply.status}")
        return _json_body(reply, label)

    def _protected_resource_issuer(self, resource: str) -> str:
        """RFC 9728: the first authorization server the resource names."""

        parsed = urlparse(resource)
        origin = f"https://{parsed.netloc}"
        path = parsed.path.rstrip("/")
        candidates = [f"{origin}/.well-known/oauth-protected-resource{path}"]
        if path:
            candidates.append(f"{origin}/.well-known/oauth-protected-resource")
        for url in candidates:
            metadata = self._get_json(url, "protected-resource metadata")
            if metadata is None:
                continue
            named = metadata.get("resource")
            if named is not None and str(named).rstrip("/") != resource.rstrip("/"):
                raise HostedUnavailable("protected-resource metadata names another resource")
            servers = metadata.get("authorization_servers") or []
            if servers:
                return _require_https(servers[0], "authorization_servers[0]")
        raise HostedUnavailable("protected-resource metadata names no authorization server")

    def _token_endpoint(self, resource: str) -> tuple[str, str]:
        """``(issuer, token_endpoint)``, discovered once per process."""

        cached = _TOKEN_ENDPOINTS.get(resource)
        if cached:
            return cached
        issuer = self._onboarding_issuer() or self._protected_resource_issuer(resource)
        base = issuer.rstrip("/")
        document = None
        for url in (
            f"{base}/.well-known/openid-configuration",
            f"{base}/.well-known/oauth-authorization-server",
        ):
            document = self._get_json(url, "issuer discovery")
            if document is not None:
                break
        if document is None:
            raise HostedUnavailable("issuer publishes no discovery document")
        if str(document.get("issuer") or "").rstrip("/") != base:
            raise HostedUnavailable("discovery document names another issuer")
        endpoint = _require_https(document.get("token_endpoint"), "token_endpoint")
        if _host(endpoint) != _host(issuer):
            raise HostedUnavailable("token_endpoint is not on the issuer's host")
        _TOKEN_ENDPOINTS[resource] = (issuer, endpoint)
        return issuer, endpoint

    def _token(self, resource: str) -> str:
        client_id = self._credential(HOOK_CLIENT_ID)
        client_secret = self._credential(HOOK_CLIENT_SECRET)
        if not client_id or not client_secret:
            raise HostedUnavailable("hook credential does not bind")
        key = hashlib.sha256(f"{client_id}\0{resource}".encode()).hexdigest()
        cached = _TOKENS.get(key)
        if cached and cached[1] > self._clock():
            return cached[0]
        refused = _TOKEN_REFUSALS.get(key)
        if refused is not None:
            raise HostedUnavailable(f"{refused} (not re-requested in this process)")
        _issuer, endpoint = self._token_endpoint(resource)
        body = urlencode(
            {
                "grant_type": "client_credentials",
                "client_id": client_id,
                "client_secret": client_secret,
                "audience": resource,
            }
        ).encode("ascii")
        reply = self._http(
            "POST",
            endpoint,
            {"Content-Type": "application/x-www-form-urlencoded", "Accept": "application/json"},
            body,
            self._timeout,
        )
        if reply.status != 200:
            # Only the issuer's own RFC 6749 §5.2 fields. The ``error`` reason is
            # kept byte-identical; ``error_description`` (whitespace collapsed,
            # the bound client id and secret redacted, then clipped) is appended
            # after it. Nothing of the request.
            code = ""
            description = ""
            try:
                payload = json.loads(reply.body.decode("utf-8"))
                code = str(payload.get("error") or "")
                raw = payload.get("error_description")
                if isinstance(raw, str):
                    description = " ".join(raw.split())
            except (UnicodeDecodeError, ValueError, AttributeError):
                code, description = "", ""
            for value in (client_secret, client_id):
                description = description.replace(value, "[redacted]")
            description = description[:TOKEN_REFUSAL_DESCRIPTION_LIMIT]
            reason = f"token request refused: HTTP {reply.status}" + (
                f" ({code[:60]})" if code else ""
            )
            if description:
                reason = f"{reason} — {description}"
            _TOKEN_REFUSALS[key] = reason
            raise HostedUnavailable(reason)
        grant = _json_body(reply, "token response")
        token = grant.get("access_token")
        if not isinstance(token, str) or not token:
            raise HostedUnavailable("token response carries no access_token")
        try:
            lifetime = float(grant.get("expires_in") or 0)
        except (TypeError, ValueError):
            lifetime = 0.0
        _TOKENS[key] = (token, self._clock() + max(0.0, lifetime - TOKEN_SKEW))
        return token

    def _drop_token(self, resource: str) -> None:
        client_id = self._credential(HOOK_CLIENT_ID) or ""
        _TOKENS.pop(hashlib.sha256(f"{client_id}\0{resource}".encode()).hexdigest(), None)

    def _post(
        self,
        resource: str,
        token: str,
        message: Mapping[str, Any],
        *,
        session_id: str | None,
        protocol: str | None,
    ) -> HttpReply:
        headers = {
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/json",
            "Accept": "application/json, text/event-stream",
        }
        if session_id:
            headers["Mcp-Session-Id"] = session_id
        if protocol:
            headers["MCP-Protocol-Version"] = protocol
        body = json.dumps(dict(message), ensure_ascii=False).encode("utf-8")
        reply = self._http("POST", resource, headers, body, self._timeout)
        if reply.status == 401:
            self._drop_token(resource)
            raise HostedUnavailable("MCP endpoint: HTTP 401 (hook principal not authenticated)")
        if reply.status == 403:
            detail = ""
            for msg in _rpc_messages(reply):
                if "error" in msg:
                    detail = ": " + _rpc_error_text(msg["error"])
            raise HostedRefused(_clip(f"HTTP 403 from the Memory MCP endpoint{detail}"))
        if reply.status >= 400:
            # 400 / 404 / 405 / 406 / 5xx: the session or the protocol failed, so
            # the record never reached a tool. Not a verdict on the record.
            raise HostedUnavailable(f"MCP endpoint: HTTP {reply.status}")
        return reply

    def _rpc(
        self,
        resource: str,
        token: str,
        request_id: int,
        method: str,
        params: Mapping[str, Any],
        *,
        session_id: str | None,
        protocol: str | None,
        error_is_verdict: bool,
    ) -> tuple[dict[str, Any], HttpReply]:
        """One JSON-RPC request. ``error_is_verdict``: a JSON-RPC error answers the
        record (``tools/call``) rather than the session (``initialize``)."""

        message = {"jsonrpc": "2.0", "id": request_id, "method": method, "params": dict(params)}
        reply = self._post(resource, token, message, session_id=session_id, protocol=protocol)
        for msg in _rpc_messages(reply):
            if msg.get("id") != request_id:
                continue
            if "error" in msg:
                if error_is_verdict:
                    if _is_authorization_error(msg["error"]):
                        raise HostedUnauthorized(_rpc_error_text(msg["error"]))
                    raise HostedRefused(_rpc_error_text(msg["error"]))
                raise HostedUnavailable(f"{method}: {_rpc_error_text(msg['error'])}")
            result = msg.get("result")
            if isinstance(result, dict):
                return result, reply
        raise HostedUnavailable(f"{method}: no JSON-RPC response for request {request_id}")

    # -- the one public operation ------------------------------------------------
    def call(self, operation: str, arguments: Mapping[str, Any]) -> HostedResult:
        """Carry one hook-lane record; never raises for a transport problem."""

        started = self._clock()
        tool = HOSTED_TOOLS.get(operation, "")
        try:
            if operation in READ_OPERATIONS:
                # Deterministic: a read is never a record to carry or retry.
                raise HostedRefused(f"{operation!r} is a read; it is carried by read(), not call()")
            if not tool:
                raise HostedUnavailable(f"operation {operation!r} has no hosted tool")
            payload = self._call(tool, hosted_arguments(operation, arguments))
        except HostedRefused as exc:
            return HostedResult(
                VERDICT_REFUSED,
                tool,
                reason=_clip(exc),
                latency_ms=self._ms(started),
                error_type=exc.error_type,
            )
        except HostedUnavailable as exc:
            return HostedResult(
                VERDICT_UNAVAILABLE, tool, reason=_clip(exc), latency_ms=self._ms(started)
            )
        status = str(payload.get("status") or "").strip().lower()
        if status in REFUSED_STATUSES:
            return HostedResult(
                VERDICT_REFUSED,
                tool,
                payload=payload,
                reason=_clip(f"{status}: {refusal_reason(payload, status)}"),
                latency_ms=self._ms(started),
            )
        from ops.memory import relay  # noqa: PLC0415

        # Judged on what was sent: a hook record never asks for supersession.
        sent = without_supersedes(operation, arguments)
        if not relay.is_settled(operation, sent, status):
            # Allowlist, not denylist (MEM-G3): an unknown or future status, or
            # one that does not fit the operation (``superseded`` for a write
            # that superseded nothing), is not a commit. Keep it owed.
            allowed = sorted(relay.settled_statuses(operation, sent))
            return HostedResult(
                VERDICT_UNAVAILABLE,
                tool,
                payload=payload,
                reason=_clip(
                    f"hosted receipt does not prove a commit: status {status or '<none>'!r} "
                    f"does not settle {operation!r} (settled statuses: {allowed}); "
                    "record stays owed"
                ),
                latency_ms=self._ms(started),
            )
        receipt = receipt_id_of(payload)
        if receipt is None:
            return HostedResult(
                VERDICT_UNAVAILABLE,
                tool,
                payload=payload,
                reason="hosted result carries no UUID receipt id",
                latency_ms=self._ms(started),
            )
        return HostedResult(
            VERDICT_OK,
            tool,
            payload=payload,
            receipt_id=receipt,
            status=status,
            latency_ms=self._ms(started),
        )

    def read(self, operation: str, arguments: Mapping[str, Any]) -> HostedResult:
        """One hosted read (``hydrate`` / ``search``); never raises for a transport problem.

        ``ok`` means the tool answered with a readable receipt; what that
        receipt says (served, partial, failed) is the caller's to judge with
        the same parser it applies to a local receipt. A refusal (JSON-RPC
        error such as ``-32010``, ``isError``, HTTP 403, undeclared argument)
        is ``refused`` with the server's message; anything else is
        ``unavailable``. Nothing is queued: a read has no later.
        """

        started = self._clock()
        tool = HOSTED_TOOLS.get(operation, "") if operation in READ_OPERATIONS else ""
        try:
            if not tool:
                raise HostedRefused(f"operation {operation!r} is not a hosted read")
            payload = self._call(tool, hosted_arguments(operation, arguments))
        except HostedRefused as exc:
            return HostedResult(
                VERDICT_REFUSED,
                tool,
                reason=_clip(exc),
                latency_ms=self._ms(started),
                error_type=exc.error_type,
            )
        except HostedUnavailable as exc:
            return HostedResult(
                VERDICT_UNAVAILABLE, tool, reason=_clip(exc), latency_ms=self._ms(started)
            )
        status = str(payload.get("status") or "").strip().lower() or None
        return HostedResult(
            VERDICT_OK,
            tool,
            payload=payload,
            receipt_id=receipt_id_of(payload),
            status=status,
            latency_ms=self._ms(started),
        )

    def _ms(self, started: float) -> int:
        return max(0, int((self._clock() - started) * 1000))

    def _call(self, tool: str, arguments: Mapping[str, Any]) -> dict[str, Any]:
        resource = self.resource()
        token = self._token(resource)
        initialized, reply = self._rpc(
            resource,
            token,
            1,
            "initialize",
            {
                "protocolVersion": PROTOCOL_VERSION,
                "capabilities": {},
                "clientInfo": dict(CLIENT_INFO),
            },
            session_id=None,
            protocol=None,
            error_is_verdict=False,
        )
        session_id = reply.headers.get("mcp-session-id") or None
        protocol = str(initialized.get("protocolVersion") or PROTOCOL_VERSION)
        self._post(
            resource,
            token,
            {"jsonrpc": "2.0", "method": "notifications/initialized"},
            session_id=session_id,
            protocol=protocol,
        )
        result, _reply = self._rpc(
            resource,
            token,
            2,
            "tools/call",
            {"name": tool, "arguments": dict(arguments)},
            session_id=session_id,
            protocol=protocol,
            error_is_verdict=True,
        )
        if result.get("isError"):
            raise HostedRefused(_tool_error_text(result))
        return _tool_payload(result)


def _flush_paths(workspace: str | Path) -> tuple[Path, Path]:
    from ops.memory import relay  # noqa: PLC0415

    parent = relay.relay_dir(workspace).parent
    return parent / FLUSH_STATE_NAME, parent / FLUSH_LOCK_NAME


@contextlib.contextmanager
def _flush_lock(lock_path: Path) -> Iterator[None]:
    lock_path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    with lock_path.open("a", encoding="utf-8") as handle:
        fcntl.flock(handle.fileno(), fcntl.LOCK_EX)
        try:
            yield
        finally:
            fcntl.flock(handle.fileno(), fcntl.LOCK_UN)


def _seconds_since(stamp: object, now: datetime) -> float | None:
    try:
        then = datetime.fromisoformat(str(stamp))
    except ValueError:
        return None
    if then.tzinfo is None:
        return None
    return (now - then).total_seconds()


def flush_due(owed: Sequence[Mapping[str, Any]], last_attempt: object, now: datetime) -> str | None:
    """Why the queue should be flushed now outside a close, or ``None``.

    Pure: ``owed`` is the pending outbox, ``last_attempt`` the recorded time of
    the previous flush attempt (anything unreadable counts as never).
    """

    if not owed:
        return None
    since = _seconds_since(last_attempt, now)
    if since is not None and 0 <= since < FLUSH_AGE_S:
        return None
    if len(owed) >= FLUSH_RECORDS:
        return f"{len(owed)} records queued"
    ages = [_seconds_since(entry.get("created_at"), now) for entry in owed]
    if any(age is None or age >= FLUSH_AGE_S for age in ages):
        return f"oldest queued record is at least {int(FLUSH_AGE_S // 60)} min old"
    return None


def claim_flush(workspace: str | Path, *, now: datetime | None = None) -> str | None:
    """Claim this window's flush for ``workspace``; the reason, or ``None``.

    Atomic across hook processes on one host: the check and the attempt record
    happen under one file lock, so at most one process flushes per window.
    Fail-closed to *not* flushing: an unreadable outbox or state claims nothing,
    and the records stay owed for the session close.
    """

    from ops.memory import relay  # noqa: PLC0415

    moment = now or datetime.now(UTC)
    try:
        state_path, lock_path = _flush_paths(workspace)
        with _flush_lock(lock_path):
            owed = relay.pending(workspace)
            try:
                last = json.loads(state_path.read_text(encoding="utf-8")).get("attempted_at")
            except (OSError, ValueError, AttributeError):
                last = None
            reason = flush_due(owed, last, moment)
            if reason is not None:
                _record_attempt(state_path, moment)
            return reason
    except (OSError, relay.RelayError):
        return None


def _clear_attempt(workspace: str | Path) -> None:
    """Forget the window after a flush that carried everything it tried.

    The window throttles retries of a *failing* flush only: after a clean
    flush the next one is due as soon as the batch is (20 records or 15 min),
    so the queue stays bounded. Best-effort; a stale marker only delays a flush
    until the session close.
    """

    from ops.memory import relay  # noqa: PLC0415

    try:
        state_path, lock_path = _flush_paths(workspace)
        with _flush_lock(lock_path):
            state_path.unlink(missing_ok=True)
    except (OSError, relay.RelayError):
        return


def _with_repository(
    operation: str, entry: Mapping[str, Any], workspace: str | Path
) -> Mapping[str, Any]:
    """The entry's arguments, with ``repository`` filled in when an older client parked it.

    Memory ADR-111 requires ``provenance.repository`` on every hook-lane write and close.
    A record parked before this client sent it would be refused for good, so the drain
    resolves the repository from the entry's workspace, the one thing that still names
    it. It is never guessed: no resolvable repository leaves the entry as it was, and the
    hosted door's refusal is the verdict.
    """

    return stamp_repository(operation, entry.get("arguments") or {}, workspace)


def stamp_repository(
    operation: str, arguments: Mapping[str, Any], workspace: str | Path
) -> Mapping[str, Any]:
    """``arguments`` naming their repository (Memory ADR-111), resolved from ``workspace``.

    ``write`` and ``close`` carry ``repository`` at the top level. A governed candidate
    (``ingest_candidate``) carries it as ``candidate.source.repository``. A value already
    present is never rewritten, and an unresolvable repository is never guessed: the
    arguments are returned as they were and the hosted door's refusal is the verdict.
    Used by the relay outbox at enqueue and by the drain, so no relay entry leaves this
    client without it.
    """

    if operation in {"write", "close"}:
        if arguments.get("repository"):
            return arguments
        repository = _workspace_repository(workspace)
        return {**arguments, "repository": repository} if repository else arguments
    if operation == "ingest_candidate":
        candidate = arguments.get("candidate")
        if not isinstance(candidate, Mapping):
            return arguments
        source = candidate.get("source")
        if not isinstance(source, Mapping) or source.get("repository"):
            return arguments
        repository = _workspace_repository(workspace)
        if not repository:
            return arguments
        stamped = {**candidate, "source": {**source, "repository": repository}}
        return {**arguments, "candidate": stamped}
    return arguments


def _workspace_repository(workspace: str | Path) -> str | None:
    from ops.memory.namespace_context import resolve_namespace_context  # noqa: PLC0415

    return resolve_namespace_context(workspace).repository


def _record_attempt(state_path: Path, moment: datetime) -> None:
    temporary = state_path.with_name(f".{state_path.name}.{os.getpid()}.tmp")
    temporary.write_text(json.dumps({"attempted_at": moment.isoformat()}) + "\n", encoding="utf-8")
    os.replace(temporary, state_path)


def drain(
    workspace: str | Path,
    *,
    transport: HostedHookTransport | None = None,
    limit: int = DRAIN_LIMIT,
) -> dict[str, Any]:
    """Carry owed relay entries through the hosted transport (Stop hook, ADR-0055).

    Each entry ends acknowledged with its hosted receipt, rejected with the
    service's refusal, or still owed. The first transport failure stops the
    drain: the endpoint that just failed is not asked again for every entry
    inside one Stop. Returns counts and the stop reason; never raises for a
    transport problem.
    """

    from ops.memory import relay  # noqa: PLC0415

    carrier = transport or HostedHookTransport()
    report: dict[str, Any] = {"acked": [], "rejected": [], "remaining": 0, "stopped": None}
    owed: Sequence[Mapping[str, Any]] = relay.pending(workspace)
    for index, entry in enumerate(owed):
        if index >= limit:
            report["stopped"] = f"drain limit {limit} reached"
            break
        ident = str(entry.get("id"))
        operation = str(entry.get("operation"))
        result = carrier.call(operation, _with_repository(operation, entry, workspace))
        if result.ok and result.receipt_id:
            try:
                # The ack re-checks the status against the entry's allowlist
                # (MEM-G3): an OK without a settled status is never delivered.
                relay.ack(
                    workspace, ident, result.receipt_id, getattr(result, "status", None) or ""
                )
            except relay.RelayError as exc:
                report["stopped"] = _clip(f"ack refused, entry stays owed: {exc}")
                break
            report["acked"].append(ident)
        elif result.refused:
            relay.reject(workspace, ident, result.reason or "refused by the hosted service")
            report["rejected"].append(ident)
        else:
            report["stopped"] = result.reason or "hosted transport unavailable"
            break
    report["remaining"] = len(relay.pending(workspace))
    if report["stopped"] is None and owed:
        _clear_attempt(workspace)
    return report
