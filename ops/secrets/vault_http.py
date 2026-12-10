#!/usr/bin/env python3
"""Bound HTTP: one read request with a vault credential, never printing it.

The agent needs an authenticated GET (a SonarCloud measure, a GitHub REST read
outside the platform proxy, a Context7 doc). The value must not pass through
the model: no ``echo $TOKEN``, no ``curl -H "Authorization: …"`` in argv, no
``.netrc``. This tool closes that gap:

* Where a credential may go is decided by the credential's own capability
  binding (``capability_bind.names_for_host``: ``capabilities.yaml``
  ``upstream_host`` -> ``secret_refs``, ``vault-mcp-bridges.json``), from the
  host and name this call uses. ``vault-http.json`` only says how to present
  it (header, format, read methods); a row there that the binding does not
  declare is refused. The credential is the first declared name that binds (or
  ``--secret``, which must be declared). A caller cannot send a name to another
  host, and an undeclared host is refused before anything is bound.
* The value is rendered into the registered header only, on an HTTPS request to
  exactly that host (``safe_https.exchange``: verified TLS, no redirects, a
  host allow-list of one). It is never in argv, the environment, a file, stdout
  or stderr.
* Methods are the host's registered read methods. Binding is not authorization:
  a write is a different decision this tool cannot make.
* ``--path`` is a request path, refused if it could change the target (``//``,
  ``@``, a scheme, ``..``, whitespace, control characters, a fragment).
* The response body goes to stdout, unless it echoes the credential: then it is
  withheld. A refusal prints the status and the provider's redacted error body
  (``provider_error.redact``), never a raw body.

Exit codes: 0 ok · 2 usage/refused request · 3 credential not bound ·
4 provider refused (HTTP >= 400) · 5 unreachable · 6 response withheld.

Usage:
  vault_http.py --host sonarcloud.io --path '/api/qualitygates/project_status?projectKey=k'
  vault_http.py --host api.github.com --path /user --secret GITHUB_TOKEN
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any

HERE = Path(__file__).resolve().parent
_OPS_LIB = HERE.parent / "lib"
for _path in (_OPS_LIB, HERE):
    if str(_path) not in sys.path:
        sys.path.insert(0, str(_path))

import capability_bind as cb  # noqa: E402
from provider_error import redact  # noqa: E402

REGISTRY = HERE / "vault-http.json"
#: The canonical invocation (the form a settings pre-approval would name).
VAULT_HTTP_COMMAND = (
    '"$HOME/.cursor-governance/.venv/bin/python" '
    '"$HOME/.cursor-governance/ops/secrets/vault_http.py"'
)
SCHEMA = "l9.vault-http.v1"
READ_METHODS = frozenset({"GET", "HEAD"})
MAX_PATH = 2000

EXIT_OK = 0
EXIT_USAGE = 2
EXIT_UNBOUND = 3
EXIT_REFUSED = 4
EXIT_UNREACHABLE = 5
EXIT_WITHHELD = 6

# A path segment set that cannot leave the registered origin once appended to
# "https://<host>": starts with one "/", no "//", no "@", no "\\", no "#",
# no whitespace or control characters.
_PATH_RE = re.compile(r"^/(?!/)[A-Za-z0-9._~!$&'()*+,;=:%/?-]*$")


def _err(message: str) -> None:
    print(f"vault_http: {message}", file=sys.stderr)


def _echoes(text: str, held: tuple[str, ...]) -> bool:
    return any(item and item in text for item in held)


def _provider_evidence(provider_body: str, held: tuple[str, ...]) -> str:
    """The provider's redacted refusal body, or a literal when it echoed the credential.

    The held credential never flows into what is printed: a body that contains
    it is replaced as a whole by a literal notice, and any other body is
    redacted for credential-shaped material only.
    """
    if _echoes(provider_body, held):
        return "provider body withheld: it echoed the credential"
    return redact(provider_body) or "no provider body"


def load_registry(path: Path | None = None) -> dict[str, dict[str, Any]]:
    """The host table. Refuses a registry that names a write method or a refused name."""
    raw = json.loads((path or REGISTRY).read_text(encoding="utf-8"))
    if raw.get("schema") != SCHEMA:
        msg = f"vault-http registry schema is not {SCHEMA}"
        raise ValueError(msg)
    hosts: dict[str, dict[str, Any]] = {}
    for host, entry in (raw.get("hosts") or {}).items():
        methods = [str(m).upper() for m in entry.get("methods") or []]
        names = [str(n) for n in entry.get("secrets") or []]
        fmt = str(entry.get("format") or "")
        if not set(methods) <= READ_METHODS:
            msg = f"vault-http registry: {host} declares a non-read method"
            raise ValueError(msg)
        if any(name in cb.REFUSED_NAMES for name in names):
            msg = f"vault-http registry: {host} names a refused credential"
            raise ValueError(msg)
        if "{value}" not in fmt or not names:
            msg = f"vault-http registry: {host} needs credential names and a {{value}} format"
            raise ValueError(msg)
        hosts[str(host).lower()] = {
            "names": names,
            "header": str(entry.get("header") or "Authorization"),
            "format": fmt,
            "methods": methods,
        }
    return hosts


def valid_path(path: str) -> bool:
    if not path or len(path) > MAX_PATH or not _PATH_RE.fullmatch(path):
        return False
    segments = path.split("?", 1)[0].split("/")
    return ".." not in segments and "." not in segments[1:]


def _send(req: urllib.request.Request, *, host: str, timeout: float) -> tuple[int, bytes]:
    """One HTTPS exchange to exactly ``host``. Test seam; raises ``HTTPError`` >= 400."""
    from safe_https import exchange

    with exchange(
        req,
        timeout=timeout,
        allowed_https_hosts=frozenset({host}),
        label="vault_http URL",
    ) as resp:
        return resp.status, resp.read()


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="One read request with a vault-bound credential; the value is never printed."
    )
    parser.add_argument("--host", required=True, help="a host registered in vault-http.json")
    parser.add_argument("--path", required=True, help="request path (and query), starting with /")
    parser.add_argument("--method", default="GET", help="a registered read method (GET, HEAD)")
    parser.add_argument(
        "--secret", dest="credential", default="", help="one of the host's declared names"
    )
    parser.add_argument("--accept", default="application/json", help="Accept header")
    parser.add_argument(
        "--timeout", type=float, default=float(os.environ.get("L9_VAULT_HTTP_TIMEOUT", "20"))
    )
    args = parser.parse_args(argv)

    registry = load_registry(REGISTRY)
    host = (args.host or "").strip().lower()
    entry = registry.get(host)
    declared = cb.names_for_host(host) if entry is not None else ()
    usable = [name for name in (entry or {}).get("names", []) if name in declared]
    if entry is None or not usable:
        # Never echo the caller's host: only registry literals are printed.
        known = sorted(
            h for h, e in registry.items() if set(e["names"]) & set(cb.names_for_host(h))
        )
        _err("host has no capability-declared credential; declared: " + ", ".join(known))
        return EXIT_USAGE
    method = (args.method or "").upper()
    if method not in entry["methods"]:
        _err(f"method refused for {host}; allowed: {', '.join(entry['methods'])}")
        return EXIT_USAGE
    if not valid_path(args.path):
        _err("path refused: it must be one '/'-rooted request path on the registered host")
        return EXIT_USAGE
    names = usable
    if args.credential:
        chosen = next((n for n in names if n == args.credential), "")
        if not chosen:
            _err(f"--secret is not declared for {host}; declared: {', '.join(names)}")
            return EXIT_USAGE
        names = [chosen]

    value = None
    used = ""
    for name in names:
        value = cb.bind(name)
        if value:
            used = name
            break
    if not value:
        for name in names:
            status = cb.bind_status(name)
            line = f"{name} not bound source={cb.literal_source(status['source'])}"
            if status.get("detail"):
                line += f" detail={status['detail']}"
            _err(line)
        _err("run capability_bind.py --check <name>; never paste a value")
        return EXIT_UNBOUND

    header_value = entry["format"].replace("{value}", value)
    req = urllib.request.Request(  # noqa: S310 - https only, host allow-list of one
        f"https://{host}{args.path}",
        method=method,
        headers={
            entry["header"]: header_value,
            "Accept": args.accept,
            "User-Agent": "l9-vault-http",
        },
    )
    held = (value, header_value)
    try:
        status, body = _send(req, host=host, timeout=args.timeout)
    except urllib.error.HTTPError as exc:
        # nosemgrep: l9.baseline.python.broad-except -- evidence best effort
        try:
            provider_body = exc.read().decode("utf-8", errors="replace")
        except Exception:  # noqa: BLE001 - evidence is best effort, the status is not
            provider_body = ""
        _err(
            f"refused: http {int(exc.code)} from {host} using {used}: "
            f"{_provider_evidence(provider_body, held)}"
        )
        return EXIT_REFUSED
    except (urllib.error.URLError, OSError, TimeoutError, ValueError) as exc:
        # The exception text can carry the URL; report its class only.
        _err(f"unreachable: {host} ({type(exc).__name__})")
        return EXIT_UNREACHABLE

    text = body.decode("utf-8", errors="replace")
    if _echoes(text, held):
        _err(f"response withheld: http {int(status)} from {host} echoed the credential")
        return EXIT_WITHHELD
    sys.stdout.write(text)
    if text and not text.endswith("\n"):
        sys.stdout.write("\n")
    return EXIT_OK


if __name__ == "__main__":
    raise SystemExit(main())
