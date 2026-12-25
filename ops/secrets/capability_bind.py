#!/usr/bin/env python3
"""In-process bind of an inventory secret — use, never export.

The capability broker is an abandoned experiment. This module is the local
replacement for GET fetchers and other in-process consumers: resolve one
already-inventoried env-var name, hold the bytes for the caller, and never put
them on stdout, stderr, ``os.environ``, a file, or a receipt.

Resolution order:

1. The name is already in the process environment (operator / CI import).
2. Infisical over HTTP (``infisical_http``) as this surface's machine identity
   (``infisical_cli_login.machine_identity``): ``L9_INFISICAL_CLIENT_ID`` +
   ``L9_INFISICAL_CLIENT_SECRET`` in the environment — the one bootstrap
   secret — or an operator's ``~/.infisical/l9-machine.json``.

One login serves every process of this user until its token expires: the access
token (never a secret value, never the client secret) is kept in the kernel keyring
by ``infisical_token_cache``. Where there is no keyring each process logs in itself.

AWS is not on this path at all. ``source=aws`` is a fault.
A name is accepted when it is in ``infisical-cursor-governance.yaml``
``root_env_keys`` (plus the aliases ``GH_TOKEN`` / ``SONARCLOUD_TOKEN``) or in
the live prod ``/`` listing (``viewSecretValue=false``). A listing failure
falls back to that committed mirror. ``CLAUDE_INFISICAL_CLIENT_SECRET``,
``INFISICAL_CLIENT_SECRET`` and the bootstrap ``L9_INFISICAL_CLIENT_SECRET``
are refused even when the vault holds them: the identity is used, never
re-issued.

``operator_only_keys`` is empty. Presence in the vault authorizes a bind on
Cursor and Claude. Values stay in this process.

A refusal keeps its evidence: a login or fetch the provider refused records the
provider's status and error body, redacted by ``provider_error.redact``, as the
status ``detail``. Values are never part of it.

Usage:
  capability_bind.py --check SEMGREP_APP_TOKEN   # names + source (+ detail) only
  capability_bind.py --list                      # every bindable name, no fetch
  capability_bind.py --for-host api.github.com   # the names registered for a host
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import sys
import urllib.parse
from collections.abc import Callable, Mapping
from pathlib import Path

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

try:
    import yaml
except ImportError:  # pragma: no cover
    yaml = None  # type: ignore[assignment]

INVENTORY = HERE / "infisical-cursor-governance.yaml"
#: Registries that bind a credential name to the one host it may be sent to.
#: Names and hosts only — never a value (capabilities.yaml contract S6).
CAPABILITY_REGISTRY = HERE / "capabilities.yaml"
BRIDGE_REGISTRY = HERE / "vault-mcp-bridges.json"
HTTP_RETRIES = 2

#: Names that must never be bound, even if they appear in an inventory edit.
REFUSED_NAMES = frozenset(
    {
        "INFISICAL_CLIENT_SECRET",
        "L9_INFISICAL_CLIENT_SECRET",
        "CLAUDE_INFISICAL_CLIENT_SECRET",
        "INFISICAL_TOKEN",
        "INFISICAL_PASSWORD",
        "AWS_SECRET_ACCESS_KEY",
        "AWS_SESSION_TOKEN",
    }
)

SOURCE_ENV = "env"
SOURCE_INFISICAL = "infisical"
SOURCE_INFISICAL_ABSENT = "infisical-machine-absent"
SOURCE_UNBOUND = "unbound"
SOURCE_REFUSED = "refused"
SOURCE_OPERATOR_ONLY_REFUSED = "operator-only-refused"
SOURCE_AWS = "aws"  # never produced; leftover is a fault in the reporter

#: ``infisical_cli_login.machine_identity`` source for the workstation file.
IDENTITY_SOURCE_PROFILE = "profile"

_VALUES: dict[str, str] = {}
_SOURCES: dict[str, str] = {}
#: Redacted provider evidence for a name that did not bind (``provider_error``).
_DETAILS: dict[str, str] = {}
_PROFILE: dict[str, str] | None = None
_PROFILE_SOURCE = ""
_PROFILE_LOADED = False
_UA_TOKEN: str | None = None
#: ``reused``: ``_UA_TOKEN`` came from the keyring, so it may have been revoked since.
#: ``rejected``: Infisical refused a reused token; this process logs in for itself.
_UA_STATE: dict[str, bool] = {"reused": False, "rejected": False}
# Only the digest is retained; environment values and identity identifiers are
# never exposed as context records. One active context, not a cross-peer cache.
_CONTEXT_FINGERPRINT: str | None = None
#: A login this process already lost. Every name binds through the same identity,
#: so once universal-auth has failed (with its own retry policy) the next name
#: cannot succeed either — and on an egress-denied host each fresh attempt cost
#: ~1.1 s, four of them per SessionStart, inside a 30 s hook budget. Cleared only
#: by ``reset_cache`` or an environment context change.
_LOGIN_STATE: dict[str, bool] = {"failed": False}
#: The redacted refusal of that lost login, reported as every name's detail.
_LOGIN_DETAIL: dict[str, str] = {}
#: ``None`` means the next allow-list read lists prod ``/`` once. A frozenset,
#: including an empty one, is the cached or injected listing and is not fetched.
_VAULT_NAMES: frozenset[str] | None = None
_NAME_RE = re.compile(r"^[A-Z][A-Z0-9_]{0,80}$")

InfisicalFn = Callable[[str], str | None]


def _inventory() -> dict:
    if yaml is None:
        return {}
    raw = yaml.safe_load(INVENTORY.read_text(encoding="utf-8")) or {}
    return raw if isinstance(raw, dict) else {}


def remember_vault_names(names: frozenset[str] | None) -> None:
    """Pin the values-off listing. ``None`` lists again on the next allow-list read."""
    global _VAULT_NAMES
    _VAULT_NAMES = names


def _listed_vault_names(env: Mapping[str, str] | None = None) -> frozenset[str]:
    """Prod ``/`` secret keys only. Failure caches an empty set and uses the mirror.

    The listing uses the caller's context. A bind that passed an explicit mapping
    must not drop into the process environment here: that switch resets the
    context and discards the value just resolved for that mapping.
    """
    global _VAULT_NAMES
    if _VAULT_NAMES is not None:
        return _VAULT_NAMES
    listed: set[str] = set()
    # nosemgrep: l9.baseline.python.broad-except -- listing fault: use mirror
    try:
        profile = _machine_profile() if env is None else _machine_profile(env)
        if profile is not None:
            query = urllib.parse.urlencode(
                {
                    "workspaceId": profile["project_id"],
                    "environment": profile["environment"],
                    "secretPath": "/",
                    "viewSecretValue": "false",
                    "include_imports": "false",
                    "expandSecretReferences": "false",
                    "recursive": "false",
                }
            )
            _token, status, payload = _identity_get(
                profile, f"/api/v3/secrets/raw?{query}", env, retries=1
            )
            if status == 200:
                for item in (payload or {}).get("secrets") or []:
                    key = str((item or {}).get("secretKey") or "")
                    if _NAME_RE.fullmatch(key):
                        listed.add(key)
    except Exception:
        listed = set()
    _VAULT_NAMES = frozenset(listed)
    return _VAULT_NAMES


def allowed_names(env: Mapping[str, str] | None = None) -> frozenset[str]:
    inv = _inventory()
    keys = {str(name) for name in (inv.get("root_env_keys") or []) if name}
    keys.update({"GH_TOKEN", "SONARCLOUD_TOKEN"})
    keys.update(_listed_vault_names(env))
    return frozenset(keys)


def operator_only_names() -> frozenset[str]:
    inv = _inventory()
    return frozenset(str(name) for name in (inv.get("operator_only_keys") or []) if name)


def reset_cache() -> None:
    """Test hook. Never call from a fetcher to 'retry' a miss with a paste."""
    global _PROFILE, _PROFILE_SOURCE, _PROFILE_LOADED, _UA_TOKEN
    global _CONTEXT_FINGERPRINT
    _VALUES.clear()
    _SOURCES.clear()
    _DETAILS.clear()
    _LOGIN_DETAIL.clear()
    _PROFILE = None
    _PROFILE_SOURCE = ""
    _PROFILE_LOADED = False
    _UA_TOKEN = None
    _UA_STATE.update(reused=False, rejected=False)
    _LOGIN_STATE["failed"] = False
    _CONTEXT_FINGERPRINT = None


def _ensure_context(env: Mapping[str, str] | None = None) -> Mapping[str, str]:
    """Invalidate all identity/value state before any different-context cache hit.

    Hash the complete mapping, including the canonical surface and route, rather
    than maintain a private list that could miss a newly consumed identity input.
    The digest stays internal and neither it nor the mapping is ever reported.
    """
    global _CONTEXT_FINGERPRINT
    import infisical_cli_login as machine_login

    source = os.environ if env is None else env
    fingerprint = hashlib.sha256(
        json.dumps(
            {
                "env": sorted(source.items()),
                "surface": machine_login.detect_surface(source),
                "route": machine_login.canonical_route(),
            },
            sort_keys=True,
            separators=(",", ":"),
        ).encode("utf-8")
    ).hexdigest()
    if fingerprint != _CONTEXT_FINGERPRINT:
        reset_cache()
        _CONTEXT_FINGERPRINT = fingerprint
    return source


def note_login_failed(env: Mapping[str, str] | None = None) -> None:
    """Record that this process's machine-identity login already failed.

    For a caller that logged in as the same identity itself (SessionStart's
    ``ensure_machine_profile``) so the binds that follow do not repeat a login
    it has just watched fail. Never a way to skip a bind: sources still read
    ``unbound`` and the plane still reports FAILED.
    """
    _ensure_context(env)
    _LOGIN_STATE["failed"] = True


def _accepted_secret(name: str, value: str) -> bool:
    if not value or "\n" in value:
        return False
    lowered = value.lower()
    if lowered in {"null", "none", "undefined"}:
        return False
    if name in value and ("secret" in lowered or "infisical" in lowered):
        return False
    return True


def _machine_profile(env: Mapping[str, str] | None = None) -> dict[str, str] | None:
    """This surface's machine identity (environment, then workstation file)."""
    global _PROFILE, _PROFILE_SOURCE, _PROFILE_LOADED
    _ensure_context(env)
    if _PROFILE_LOADED:
        return _PROFILE
    _PROFILE_LOADED = True
    import infisical_cli_login as machine_login

    _PROFILE_SOURCE, _PROFILE = machine_login.machine_identity(env)
    return _PROFILE


def _identity_source(env: Mapping[str, str] | None = None) -> str:
    """Where this surface's machine identity came from: ``env``, ``profile`` or ``\"\"``."""
    _ensure_context(env)
    _machine_profile() if env is None else _machine_profile(env)
    return _PROFILE_SOURCE


def _operator_surface(env: Mapping[str, str] | None = None) -> bool:
    source = _ensure_context(env)
    if (source.get("CLAUDE_CODE_REMOTE") or "").strip():
        return False
    identity_source = _identity_source() if env is None else _identity_source(env)
    return identity_source == IDENTITY_SOURCE_PROFILE


def _ua_token(profile: dict[str, str], env: Mapping[str, str] | None = None) -> str | None:
    """This identity's access token: this process's, then the keyring's, then a login."""
    global _UA_TOKEN
    _ensure_context(env)
    if _UA_TOKEN:
        return _UA_TOKEN
    import infisical_token_cache

    identity = (profile["host"], profile["client_id"], profile["client_secret"])
    if not _UA_STATE["rejected"]:
        _UA_TOKEN = infisical_token_cache.load(*identity)
        if _UA_TOKEN:
            _UA_STATE["reused"] = True
            return _UA_TOKEN
    if _LOGIN_STATE["failed"]:
        return None
    from infisical_http import last_login_refusal, universal_auth_grant

    token, lifetime_s = universal_auth_grant(*identity, retries=HTTP_RETRIES)
    if not token:
        _LOGIN_STATE["failed"] = True
        refusal = last_login_refusal()
        if refusal:
            _LOGIN_DETAIL["detail"] = (
                f"login refused: http {int(refusal.get('status') or 0)}: "
                f"{refusal.get('error') or 'no provider body'}"
            )
        return None
    infisical_token_cache.store(*identity, token, lifetime_s)
    _UA_TOKEN = token
    return _UA_TOKEN


def _identity_get(
    profile: dict[str, str],
    path: str,
    env: Mapping[str, str] | None = None,
    *,
    retries: int,
) -> tuple[str | None, int, dict]:
    """``(token used, status, payload)`` of one read as this identity.

    No token (the login failed) is ``(None, 0, {})``. A reused token that Infisical
    rejects is replaced by exactly one login, and the read is sent once more; a token this
    process logged in for is never retried.
    """
    global _UA_TOKEN
    from infisical_http import infisical_req, token_rejected

    token = _ua_token(profile) if env is None else _ua_token(profile, env)
    if not token:
        return None, 0, {}
    status, payload = infisical_req(profile["host"], "GET", path, token, retries=retries)
    if not (_UA_STATE["reused"] and token_rejected(status, payload or {})):
        return token, status, payload
    _UA_TOKEN = None
    _UA_STATE.update(reused=False, rejected=True)
    token = _ua_token(profile) if env is None else _ua_token(profile, env)
    if not token:
        return None, 0, {}
    status, payload = infisical_req(profile["host"], "GET", path, token, retries=retries)
    return token, status, payload


def _secret_from_payload(payload: dict, name: str) -> str | None:
    secret = payload.get("secret")
    if isinstance(secret, dict) and str(secret.get("secretKey") or "") == name:
        value = str(secret.get("secretValue") or "").strip()
        return value or None
    for item in payload.get("secrets") or []:
        if isinstance(item, dict) and str(item.get("secretKey") or "") == name:
            value = str(item.get("secretValue") or "").strip()
            return value or None
    return None


def _from_machine_profile(name: str, env: Mapping[str, str] | None = None) -> str | None:
    """One secret as this surface's machine identity, over Infisical HTTP."""
    _ensure_context(env)
    profile = _machine_profile() if env is None else _machine_profile(env)
    if profile is None:
        return None
    query = urllib.parse.urlencode(
        {
            "workspaceId": profile["project_id"],
            "environment": profile["environment"],
            "secretPath": "/",
            "viewSecretValue": "true",
            "include_imports": "false",
            "recursive": "false",
        }
    )
    path = f"/api/v3/secrets/raw/{urllib.parse.quote(name, safe='')}?{query}"
    token, status, payload = _identity_get(profile, path, env, retries=HTTP_RETRIES)
    if not token:
        return None
    raw_value = _secret_from_payload(payload if isinstance(payload, dict) else {}, name)
    if status != 200:
        from provider_error import redact

        provider_body = str((payload.get("error") if isinstance(payload, dict) else "") or "")
        # The identity token never flows into the detail: a body that echoes it
        # is withheld whole; any other body is redacted for credential shapes.
        evidence = (
            "provider body withheld: it echoed the identity token"
            if token in provider_body
            else (redact(provider_body) or "no provider body")
        )
        _DETAILS[name] = f"secret fetch refused: http {int(status)}: {evidence}"
        return None
    if not raw_value or not _accepted_secret(name, raw_value):
        _DETAILS[name] = "secret fetch: http 200 but no usable value for this name"
        return None
    return raw_value


def _resolve(
    name: str,
    *,
    infisical_cli: InfisicalFn | None = None,
    env: Mapping[str, str] | None = None,
) -> tuple[str, str | None]:
    context = _ensure_context(env)
    # Preserve the no-argument private test seams for default callers as well
    # as the name-only injected fetch callback; explicit contexts flow in full.
    kwargs = {} if env is None else {"env": env}
    if name in REFUSED_NAMES:
        source, value = SOURCE_REFUSED, None
    elif name not in allowed_names(**kwargs):
        source, value = SOURCE_UNBOUND, None
    elif name in operator_only_names() and not _operator_surface(**kwargs):
        source, value = SOURCE_OPERATOR_ONLY_REFUSED, None
    else:
        present = (context.get(name) or "").strip()
        if present:
            source, value = SOURCE_ENV, present
        elif infisical_cli is None and _machine_profile(**kwargs) is None:
            source, value = SOURCE_INFISICAL_ABSENT, None
        else:
            resolved = (
                infisical_cli(name)
                if infisical_cli is not None
                else _from_machine_profile(name, **kwargs)
            )
            source, value = (SOURCE_INFISICAL, resolved) if resolved else (SOURCE_UNBOUND, None)
    return source, value


def bind(
    name: str,
    *,
    infisical_cli: InfisicalFn | None = None,
    env: Mapping[str, str] | None = None,
) -> str | None:
    """Return the bound value, or None. Never prints. Never writes ``os.environ``."""
    _ensure_context(env)
    if name in _VALUES:
        return _VALUES[name]
    source, value = _resolve(name, infisical_cli=infisical_cli, env=env)
    _SOURCES[name] = source
    if value:
        _VALUES[name] = value
        return value
    return None


def bind_first(
    *names: str,
    infisical_cli: InfisicalFn | None = None,
    env: Mapping[str, str] | None = None,
) -> str | None:
    """Bind the first name that resolves. Used by fetchers with alias env tuples."""
    _ensure_context(env)
    for name in names:
        value = bind(name, infisical_cli=infisical_cli, env=env)
        if value:
            return value
    return None


#: Every source this module reports. ``literal_source`` maps a reported value
#: back to one of these module constants, so a caller that prints a source prints
#: a literal owned by this module and never a value derived from a bind result
#: (CodeQL py/clear-text-logging-sensitive-data treats bind results as secret).
KNOWN_SOURCES = (
    SOURCE_ENV,
    SOURCE_INFISICAL,
    SOURCE_INFISICAL_ABSENT,
    SOURCE_UNBOUND,
    SOURCE_REFUSED,
    SOURCE_OPERATOR_ONLY_REFUSED,
    SOURCE_AWS,
)


def literal_source(raw: object) -> str:
    """The module's own constant for ``raw``, or ``"unknown"``. Never ``raw`` itself."""
    for known in KNOWN_SOURCES:
        if raw == known:
            return known
    return "unknown"


def bind_status(name: str, *, env: Mapping[str, str] | None = None) -> dict[str, str | bool]:
    """Availability only. The value is never included.

    ``detail`` is present only when the provider refused this name or the login
    it depends on: the provider's status and redacted error body.
    """
    _ensure_context(env)
    if name not in _SOURCES:
        bind(name, env=env)
    source = _SOURCES.get(name, SOURCE_UNBOUND)
    bound = source in {SOURCE_ENV, SOURCE_INFISICAL}
    status: dict[str, str | bool] = {"name": name, "bound": bound, "source": source}
    if not bound:
        detail = _DETAILS.get(name) or (
            _LOGIN_DETAIL.get("detail", "") if _LOGIN_STATE["failed"] else ""
        )
        if detail:
            status["detail"] = detail
    return status


def _host_of(raw: str) -> str:
    """A bare lowercase hostname, or ``""`` for anything else (URL, host:port, path)."""
    host = (raw or "").strip().lower()
    if not host or not re.fullmatch(r"[a-z0-9](?:[a-z0-9.-]{0,251}[a-z0-9])?", host):
        return ""
    return host


def host_registry() -> dict[str, tuple[str, ...]]:
    """Every host a registered credential may be sent to, and the names for it.

    The capability bindings are the authority: ``capabilities.yaml``
    (``upstream_host`` -> ``secret_refs``) and ``vault-mcp-bridges.json`` (bridge
    URL host -> ``secret``). A transport table (``vault-http.json``) is not a
    source: it says *how* to present a credential, never *where* it may go.
    Names and hosts only.
    """
    from urllib.parse import urlsplit

    mapping: dict[str, list[str]] = {}

    def add(host: object, names: object) -> None:
        key = _host_of(str(host or ""))
        if not key:
            return
        bucket = mapping.setdefault(key, [])
        for name in names if isinstance(names, (list, tuple)) else [names]:
            text = str(name or "")
            if _NAME_RE.fullmatch(text) and text not in bucket and text not in REFUSED_NAMES:
                bucket.append(text)

    if yaml is not None and CAPABILITY_REGISTRY.is_file():
        raw = yaml.safe_load(CAPABILITY_REGISTRY.read_text(encoding="utf-8")) or {}
        for entry in raw.get("capabilities") or []:
            if isinstance(entry, dict):
                add(entry.get("upstream_host"), entry.get("secret_refs") or [])
    if BRIDGE_REGISTRY.is_file():
        raw = json.loads(BRIDGE_REGISTRY.read_text(encoding="utf-8"))
        for entry in (raw.get("bridges") or {}).values():
            if isinstance(entry, dict):
                add(urlsplit(str(entry.get("url") or "")).hostname, entry.get("secret"))
    return {host: tuple(names) for host, names in mapping.items()}


def names_for_host(host: str) -> tuple[str, ...]:
    """The credential names registered for ``host`` (a bare hostname), or ``()``."""
    return host_registry().get(_host_of(host), ())


def listable_names(env: Mapping[str, str] | None = None) -> list[str]:
    """Every bindable name, sorted. Values-off listing + mirror; nothing is fetched."""
    names = allowed_names() if env is None else allowed_names(env)
    return sorted(name for name in names if name not in REFUSED_NAMES)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Bind an inventory secret in-process (never print it)."
    )
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument(
        "--check",
        action="store_true",
        help="report bound/source (and a refusal's redacted provider detail); never values",
    )
    mode.add_argument(
        "--list",
        action="store_true",
        help="print every bindable name (values-off listing + mirror); fetches no value",
    )
    mode.add_argument(
        "--for-host",
        metavar="HOST",
        help="report the names registered for HOST and whether each binds; never values",
    )
    parser.add_argument(
        "names",
        nargs="*",
        help="inventory env-var names, or legacy openclaw-igorbot/<svc>#<key> refs",
    )
    args = parser.parse_args(argv)

    if args.list:
        for name in listable_names():
            print(name)
        return 0

    if args.for_host is not None:
        registry = host_registry()
        key = _host_of(args.for_host)
        # Echo only the registry's own host literal, never the caller's argument.
        shown_host = next((known for known in registry if known == key), "")
        if not shown_host:
            print("<host-not-registered>: no credential is registered for this host")
            return 2
        any_bound = False
        for name in registry[shown_host]:
            status = bind_status(name)
            source = literal_source(status["source"])
            label = "bound" if status["bound"] else source
            any_bound = any_bound or bool(status["bound"])
            line = f"{shown_host} {name}: {label} source={source}"
            if status.get("detail"):
                line += f" detail={status['detail']}"
            print(line)
        return 0 if any_bound else 1

    if not args.names:
        parser.error("--check needs at least one name")

    from legacy_refs import infisical_name, is_legacy_ref

    exit_code = 0
    allowed = allowed_names()
    for raw in args.names:
        # A legacy AWS ref means its Infisical name (ADR-0053); it never routes
        # to AWS. An unmapped ref checks as a name that is not in the inventory.
        name = (infisical_name(raw) or "<unmapped-legacy-ref>") if is_legacy_ref(raw) else raw
        status = bind_status(name)
        source = literal_source(status["source"])
        label = "bound" if status["bound"] else source
        # The name is echoed only when it is an inventory name (a literal of the
        # inventory), never the caller's raw argument.
        shown = next((known for known in allowed if known == name), "<not-in-inventory>")
        line = f"{shown}: {label} source={source}"
        if status.get("detail"):
            line += f" detail={status['detail']}"
        print(line)
        if not status["bound"]:
            exit_code = 1
    return exit_code


if __name__ == "__main__":
    raise SystemExit(main())
