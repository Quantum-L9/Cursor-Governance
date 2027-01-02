#!/usr/bin/env python3
"""The State port that goes through L9-Ops-MCP (STATE-CONSUMPTION-CONVERGENCE).

Agent -> L9-Ops-MCP -> Gate SDK -> Gate -> State. This surface holds no Gate SDK and no Gate
signing key on this route: it signs in to L9-Ops-MCP as its own machine client, and L9-Ops-MCP
signs the State packet with this surface's own key and node, which it holds. State records the
same principal either way.

It is one :class:`cto_state_backend.StatePort`: the same request shapes go in and the same
answer shapes come out as on :class:`cto_state_backend.GateStatePort`, so the record kinds, the
reconciliation of an unknown outcome and every CLI above the port are unchanged.

Which route a surface uses is ``agent_transport.route`` in ``ops/config/state-binding.json``,
a committed decision and never an environment variable. There is no fallback from one route to
the other: a route that cannot answer is :class:`cto_state_backend.StateUnavailable`.
"""

from __future__ import annotations

import json
import os
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from collections.abc import Callable, Mapping
from pathlib import Path
from typing import Any

_HERE = str(Path(__file__).resolve().parent)
if _HERE not in sys.path:
    sys.path.insert(0, _HERE)

import cto_state_backend as backend  # noqa: E402 - sibling module

ROUTE_GATE_SDK = "gate-sdk"
ROUTE_OPS_MCP = "ops-mcp"
ROUTES = frozenset({ROUTE_GATE_SDK, ROUTE_OPS_MCP})
TOOL = "state_call"
#: One question to L9-Ops-MCP. Gate gives the node 30 s; the server gives Gate 15 s.
TIMEOUT_SECONDS = 25.0
LOGIN_TIMEOUT_SECONDS = 10.0
_JSON = "application/json"

#: L9-Ops-MCP's codes that mean the request never reached State and never will as sent.
_NOT_SENT = frozenset(
    {
        "ACTION_NOT_ADMITTED",
        "GATE_REFUSED",
        "INVALID_ARGUMENT",
        "MACHINE_SIGN_IN_REQUIRED",
        "NOT_CONFIGURED",
        "NOT_SIGNED_IN",
        "PERMISSION_REQUIRED",
        "SCOPE_NOT_READABLE",
        "SCOPE_NOT_WRITABLE",
    }
)

Opener = Callable[[urllib.request.Request, float], tuple[int, bytes]]
Binder = Callable[[str], "str | None"]


class OpsMcpAnswer(RuntimeError):
    """L9-Ops-MCP answered, and the answer is not a State answer. ``code`` is its own code."""

    def __init__(self, code: str, message: str) -> None:
        super().__init__(f"{code}: {message}")
        self.code = code


class OpsMcpRefused(backend.StateUnavailable):
    """L9-Ops-MCP or Gate refused this caller: an answer about authority, not an outage."""

    def __init__(self, code: str, message: str) -> None:
        super().__init__(message)
        self.code = code


#: Codes that say "you may not", as opposed to "this was malformed" or "not configured".
_AUTHORITY = frozenset(
    {
        "GATE_REFUSED",
        "MACHINE_SIGN_IN_REQUIRED",
        "PERMISSION_REQUIRED",
        "SCOPE_NOT_READABLE",
        "SCOPE_NOT_WRITABLE",
    }
)


def _open(request: urllib.request.Request, timeout: float) -> tuple[int, bytes]:
    """One HTTPS exchange: ``(status, body)``. No answer raises ConnectionError or TimeoutError."""
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:  # noqa: S310 - https only, checked in __init__
            return int(response.status), response.read()
    except urllib.error.HTTPError as exc:
        return int(exc.code), exc.read()
    except TimeoutError:
        raise
    except urllib.error.URLError as exc:
        if isinstance(exc.reason, TimeoutError):
            raise TimeoutError(str(exc.reason)) from exc
        raise ConnectionError(str(exc.reason)) from exc


def _binding() -> dict[str, Any]:
    return dict(json.loads(backend.STATE_BINDING.read_text(encoding="utf-8")))


def agent_route(binding: Mapping[str, Any] | None = None) -> str:
    """The route agent surfaces reach State by. Absent: the Gate SDK route, as before."""
    document = _binding() if binding is None else binding
    route = str((document.get("agent_transport") or {}).get("route") or ROUTE_GATE_SDK)
    if route not in ROUTES:
        raise backend.StateUnavailable(
            "agent_transport.route in ops/config/state-binding.json must be one of "
            f"{sorted(ROUTES)}"
        )
    return route


def _https(name: str, value: Any) -> str:
    parts = urllib.parse.urlsplit(str(value or ""))
    if parts.scheme != "https" or not parts.hostname:
        raise backend.StateUnavailable(f"agent_transport.ops_mcp.{name} must be an https URL")
    return str(value)


def _surface(env: Mapping[str, str]) -> str:
    """The surface this process signs in as: the rule ``gate_client_overrides`` uses for a key."""
    root = str(Path(_HERE).parents[1])
    if root not in sys.path:
        sys.path.insert(0, root)
    from ops.memory.agent_identity import CURSOR, resolve_agent_id  # noqa: PLC0415

    return str(CURSOR if env.get("CURSOR_AGENT", "").strip() else resolve_agent_id(env) or "")


def _secrets_module(name: str) -> Any:
    secrets_dir = str(Path(_HERE).parent / "secrets")
    if secrets_dir not in sys.path:
        sys.path.insert(0, secrets_dir)
    return __import__(name)


def _default_binder() -> Binder:
    bind: Binder = _secrets_module("capability_bind").bind
    return bind


def _token_cache() -> Any | None:
    """The kernel-keyring cache the Infisical login uses; None where it cannot be loaded."""
    try:
        return _secrets_module("infisical_token_cache")
    except ImportError:
        return None


class OpsMcpStatePort:
    """The live port over L9-Ops-MCP's ``state_call`` tool.

    ``principal`` is the node L9-Ops-MCP signs this surface's packets as; State admits an inbox
    read or ack only as that name, exactly as on the Gate SDK route with its own name.
    """

    def __init__(
        self,
        tenant: str,
        *,
        env: Mapping[str, str] | None = None,
        binding: Mapping[str, Any] | None = None,
        bind: Binder | None = None,
        opener: Opener = _open,
        cache: Any | None = None,
        pause: Callable[[float], None] = time.sleep,
    ) -> None:
        source = os.environ if env is None else env
        document = _binding() if binding is None else binding
        settings = (document.get("agent_transport") or {}).get("ops_mcp")
        if not isinstance(settings, dict):
            raise backend.StateUnavailable(
                "ops/config/state-binding.json has no agent_transport.ops_mcp; State was not asked"
            )
        if str(settings.get("tenant") or tenant) != tenant:
            raise backend.StateUnavailable(
                f"L9-Ops-MCP serves tenant {settings.get('tenant')!r}, not {tenant!r}"
            )
        actor = _surface(source)
        surface = (settings.get("surfaces") or {}).get(actor)
        if not isinstance(surface, dict):
            raise backend.StateUnavailable(
                f"no L9-Ops-MCP sign-in for surface {actor or 'unknown'!r}"
            )
        self._url = _https("url", settings.get("url"))
        self._token_url = _https("token_url", settings.get("token_url"))
        self._audience = str(settings.get("audience") or self._url)
        bind = bind or _default_binder()
        names = (
            str(surface["client_id_vault_name"]),
            str(surface["client_secret_vault_name"]),
        )
        values = [bind(name) for name in names]
        missing = [name for name, value in zip(names, values, strict=True) if not value]
        if missing:
            raise backend.StateUnavailable(
                f"L9-Ops-MCP sign-in not bound: {', '.join(missing)}", unreachable=True
            )
        self._client_id, self._client_secret = (str(value) for value in values)
        self._opener = opener
        self._cache = _token_cache() if cache is None else cache
        self._pause = pause
        self._shapes = backend._wire()  # noqa: SLF001 - one wire contract for both routes
        self._token: str | None = None
        self.principal: str = str(surface.get("node") or actor)

    # ------------------------------------------------------------------ sign-in

    def _login(self) -> str:
        """A client-credentials token for this surface's own machine client. Never printed."""
        body = urllib.parse.urlencode(
            {
                "grant_type": "client_credentials",
                "client_id": self._client_id,
                "client_secret": self._client_secret,
                "audience": self._audience,
            }
        ).encode("utf-8")
        request = urllib.request.Request(  # noqa: S310 - https only, checked in __init__
            self._token_url,
            data=body,
            headers={"Content-Type": "application/x-www-form-urlencoded", "Accept": _JSON},
            method="POST",
        )
        try:
            status, raw = self._opener(request, LOGIN_TIMEOUT_SECONDS)
        except (ConnectionError, TimeoutError) as exc:
            raise backend.StateUnavailable(
                f"L9-Ops-MCP sign-in got no answer ({type(exc).__name__})", unreachable=True
            ) from exc
        if status != 200:
            raise backend.StateUnavailable(f"L9-Ops-MCP sign-in was refused (HTTP {status})")
        try:
            document = json.loads(raw)
            token, lifetime = str(document["access_token"]), int(document.get("expires_in") or 0)
        except (KeyError, TypeError, ValueError) as exc:
            raise backend.StateUnavailable("L9-Ops-MCP sign-in answered no token") from exc
        if self._cache is not None:
            self._cache.store(
                self._token_url, self._client_id, self._client_secret, token, lifetime
            )
        return token

    def _bearer(self) -> str:
        if self._token is None and self._cache is not None:
            self._token = self._cache.load(self._token_url, self._client_id, self._client_secret)
        if self._token is None:
            self._token = self._login()
        return self._token

    def _forget(self) -> None:
        if self._token is not None and self._cache is not None:
            self._cache.forget(self._token)
        self._token = None

    # ------------------------------------------------------------------ one call

    def _post(self, body: bytes) -> tuple[int, bytes]:
        request = urllib.request.Request(  # noqa: S310 - https only, checked in __init__
            self._url,
            data=body,
            headers={
                "Content-Type": _JSON,
                "Accept": f"{_JSON}, text/event-stream",
                "Authorization": f"Bearer {self._bearer()}",
            },
            method="POST",
        )
        return self._opener(request, TIMEOUT_SECONDS)

    def _ask(self, action: str, sent: dict[str, Any]) -> dict[str, Any]:
        """One ``tools/call``. Returns L9-Ops-MCP's own document (``ok`` true or false)."""
        body = json.dumps(
            {
                "jsonrpc": "2.0",
                "id": 1,
                "method": "tools/call",
                "params": {"name": TOOL, "arguments": {"action": action, "request": sent}},
            }
        ).encode("utf-8")
        status, raw = self._post(body)
        if status == 401:
            # A token the server no longer accepts is dropped; one fresh sign-in, once. The
            # request was refused before any tool ran, so sending it again repeats nothing.
            self._forget()
            status, raw = self._post(body)
        if status == 401:
            raise backend.StateUnavailable("L9-Ops-MCP refused this surface's sign-in (HTTP 401)")
        if status in (502, 503, 504):
            raise ConnectionError(f"L9-Ops-MCP answered HTTP {status}")
        if status != 200:
            raise OpsMcpAnswer("HTTP", f"L9-Ops-MCP answered HTTP {status}")
        try:
            envelope = json.loads(raw)
        except ValueError as exc:
            raise OpsMcpAnswer("MALFORMED", "the answer is not JSON") from exc
        result = envelope.get("result") if isinstance(envelope, dict) else None
        document = result.get("structuredContent") if isinstance(result, dict) else None
        if not isinstance(document, dict) or not isinstance(document.get("ok"), bool):
            error = envelope.get("error") if isinstance(envelope, dict) else None
            reason = str(error.get("message"))[:200] if isinstance(error, dict) else "no verdict"
            raise OpsMcpAnswer("MALFORMED", f"not a tool answer: {reason}")
        return document

    def call(self, action: str, request: dict[str, Any]) -> dict[str, Any]:
        asked, answered = self._shapes[action]
        sent = asked.model_validate(request).model_dump(mode="json", exclude_none=True)
        mutation = backend._CLIENT_ACTIONS[action]  # noqa: SLF001 - this consumer's one action list
        document = self._ask(action, sent)
        if not document["ok"] and not mutation and _passing(document):
            # Gate said the node behind it did not answer: a read is asked once more.
            self._pause(backend.READ_RETRY_PAUSE_SECONDS)
            document = self._ask(action, sent)
        if not document["ok"]:
            raise _refusal(document.get("error") or {}, action)
        payload = document.get("result")
        if not isinstance(payload, dict):
            raise OpsMcpAnswer("MALFORMED", "the tool answer carries no State answer")
        if payload.get("status") == "failed":
            answered = self._shapes["failed"][1]
        return dict(answered.model_validate(payload).model_dump(mode="json"))


def _passing(document: Mapping[str, Any]) -> bool:
    error = document.get("error") or {}
    return error.get("code") == "GATE_ERROR" and bool(error.get("retryable"))


def _refusal(error: Mapping[str, Any], action: str) -> BaseException:
    """L9-Ops-MCP's error as the exception the store already knows how to read.

    No answer from Gate is a ConnectionError or TimeoutError (``_no_answer``). A request that was
    never sent is :class:`StateUnavailable`, so a mutation is not reconciled and re-sent for
    nothing. Anything else is an unknown outcome, which the store reconciles by operation id.
    """
    code = str(error.get("code") or "UNNAMED")
    message = str(error.get("message") or "")[:300]
    if code == "GATE_UNREACHABLE":
        return ConnectionError(f"{action}: {message}")
    if code == "GATE_TIMEOUT":
        return TimeoutError(f"{action}: {message}")
    if code in _NOT_SENT:
        text = f"L9-Ops-MCP did not send {action}: {code}: {message}"
        return OpsMcpRefused(code, text) if code in _AUTHORITY else backend.StateUnavailable(text)
    return OpsMcpAnswer(code, message)


__all__ = [
    "ROUTES",
    "ROUTE_GATE_SDK",
    "ROUTE_OPS_MCP",
    "OpsMcpAnswer",
    "OpsMcpRefused",
    "OpsMcpStatePort",
    "agent_route",
]
