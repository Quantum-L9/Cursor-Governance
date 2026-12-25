#!/usr/bin/env python3
"""Infisical HTTP transport — the one client every secrets consumer shares.

Split out of ``port_aws_to_infisical.py`` so binding a secret no longer imports
the AWS migration tool: the agent secrets plane is Infisical only, and nothing
on the bind path may depend on AWS. Never logs hosts, paths or payloads — those
can carry secret material; callers map status 0 to unreachable.
"""

from __future__ import annotations

import json
import os
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any

_OPS_LIB = Path(__file__).resolve().parent.parent / "lib"
_SECRETS = Path(__file__).resolve().parent
for _path in (_OPS_LIB, _SECRETS):
    if str(_path) not in sys.path:
        sys.path.insert(0, str(_path))

import infisical_token_cache  # noqa: E402
from safe_https import exchange  # noqa: E402

DEFAULT_HOST = "https://app.infisical.com"

#: The only host this transport will send a machine identity to.
CANONICAL_HTTPS_HOSTS = frozenset({"app.infisical.com"})


def token_rejected(status: int, payload: dict[str, Any]) -> bool:
    """Whether Infisical refused the access token itself, not what it was used for.

    401 is a revoked or unknown token. An expired or malformed one is answered 403 with
    ``"error": "TokenError"`` (Infisical ``backend/src/server/plugins/error-handler.ts``);
    any other 403 is a permission the identity does not have, which no new login changes.
    """
    return status == 401 or (status == 403 and "TokenError" in str(payload.get("error") or ""))


def infisical_req(
    host: str,
    method: str,
    path: str,
    token: str | None = None,
    body: dict[str, Any] | None = None,
    retries: int = 6,
) -> tuple[int, dict[str, Any]]:
    data = json.dumps(body).encode() if body is not None else None
    headers: dict[str, str] = {}
    if body is not None:
        headers["Content-Type"] = "application/json"
    if token:
        headers["Authorization"] = f"Bearer {token}"
    delay = 1.5
    last_status = 0
    last_payload: dict[str, Any] = {}
    timeout = float(os.environ.get("L9_INFISICAL_HTTP_TIMEOUT", "8"))
    for attempt in range(retries):
        req = urllib.request.Request(f"{host}{path}", data=data, method=method, headers=headers)
        try:
            with exchange(
                req,
                timeout=timeout,
                allowed_https_hosts=CANONICAL_HTTPS_HOSTS,
                label="Infisical URL",
            ) as resp:
                raw = resp.read().decode()
                return resp.status, json.loads(raw) if raw else {}
        except urllib.error.HTTPError as e:
            snippet = e.read().decode(errors="replace")[:400]
            last_status, last_payload = e.code, {"error": snippet}
            if token and token_rejected(last_status, last_payload):
                # A token another process logged in for is dropped for every process, so
                # whichever caller comes next logs in instead of being refused again.
                infisical_token_cache.forget(token)
            if e.code != 429 or attempt == retries - 1:
                return last_status, last_payload
            time.sleep(delay)
            delay = min(delay * 2, 20)
        except (urllib.error.URLError, TimeoutError, OSError):
            # DNS / TLS / socket / deadline. Do not echo host, path, or
            # exception text — those can carry secret material. Callers map
            # status 0 to unbound/degraded.
            last_status, last_payload = 0, {"error": "infisical-unreachable"}
            if attempt == retries - 1:
                return last_status, last_payload
            time.sleep(delay)
            delay = min(delay * 2, 20)
    return last_status, last_payload


#: The last universal-auth refusal in this process: ``{"status", "error"}`` with
#: the provider's body redacted, or empty after a successful login. Kept so a
#: ``LOGIN_REFUSED`` says *why* (revoked, wrong secret, unreachable) instead of
#: discarding the only evidence the provider returned.
_LOGIN_REFUSAL: dict[str, Any] = {}


def last_login_refusal() -> dict[str, Any] | None:
    """The redacted evidence of the last refused login, or ``None``."""
    return dict(_LOGIN_REFUSAL) if _LOGIN_REFUSAL else None


def universal_auth_login(host: str, client_id: str, client_secret: str, *, retries: int = 2) -> str:
    """An access token for a machine identity, or "" on failure. Never logs values."""
    return universal_auth_grant(host, client_id, client_secret, retries=retries)[0]


def _lifetime_s(payload: dict[str, Any]) -> int:
    """The seconds this token lives, or 0 when Infisical did not say."""
    try:
        return max(0, int(payload.get("expiresIn") or 0))
    except (TypeError, ValueError):
        return 0


def universal_auth_grant(
    host: str, client_id: str, client_secret: str, *, retries: int = 2
) -> tuple[str, int]:
    """``universal_auth_login`` and the token's lifetime in seconds (0 when unknown)."""
    status, payload = infisical_req(
        host,
        "POST",
        "/api/v1/auth/universal-auth/login",
        body={"clientId": client_id, "clientSecret": client_secret},
        retries=retries,
    )
    token = str((payload or {}).get("accessToken") or "").strip()
    _LOGIN_REFUSAL.clear()
    if status == 200 and token:
        return token, _lifetime_s(payload)
    from provider_error import redact

    provider_body = str(((payload or {}).get("error") if isinstance(payload, dict) else "") or "")
    # The client secret never flows into the evidence: a body that echoes it is
    # withheld whole; any other body is redacted for credential shapes.
    evidence = (
        "provider body withheld: it echoed the client secret"
        if client_secret and client_secret in provider_body
        else (redact(provider_body) or "no provider body")
    )
    _LOGIN_REFUSAL.update({"status": int(status), "error": evidence})
    return "", 0


__all__ = [
    "DEFAULT_HOST",
    "infisical_req",
    "last_login_refusal",
    "token_rejected",
    "universal_auth_grant",
    "universal_auth_login",
]
