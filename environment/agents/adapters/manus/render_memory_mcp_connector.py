#!/usr/bin/env python3
"""Render and check the Manus hosted Memory connector contract.

Manus reaches Memory as a Manus custom MCP server pointing at the hosted
resource, authorized through the ``manus-native`` public PKCE client. Every
client fact is derived from ``ops/config/memory-auth0-onboarding.yaml``; this
module never invents one. The resource identifier is referenced by pointer, not
spelled, in the committed connector (the egress boundary lists that host); the
``--print-form`` mode resolves it at runtime for the operator.

The one field the operator owns is ``actor_admission``: ``UNBOUND`` until the
operator binds the (subject, ``manus-native`` client id) pair to the Manus actor
on the Memory server, then ``BOUND`` with an evidence record. Flipping it is a
data change to the committed connector, checked here; nothing in this adapter
writes the server-side binding. While unbound the server answers read-only
tools and refuses every consequential write.

Manus's own documentation (https://manus.im/docs/integrations/custom-mcp)
names three form fields: server name, server URL and authentication. It is
silent on OAuth client fields, so their shape is recorded as UNKNOWN rather
than guessed.

Modes (default ``--check``): ``--check`` exits 1 on drift, ``--write`` rewrites
the committed connector keeping its ``actor_admission``, ``--print-form`` prints
the documented Manus form values. Retired stdio/HMAC flags refuse with exit 2
and never read or write a file.
"""

from __future__ import annotations

import argparse
import datetime as _dt
import json
import sys
from pathlib import Path
from typing import Any

import yaml

ADAPTER_RELATIVE = Path("environment/agents/adapters/manus")
CONNECTOR_NAME = "memory-mcp-connector.json"
ONBOARDING_RELATIVE = "ops/config/memory-auth0-onboarding.yaml"
REGISTRATION = "manus-native"
SERVER_NAME = "l9-memory-manus"
MANUS_DOCS = "https://manus.im/docs/integrations/custom-mcp"
ACTOR_REF = "l9.actor-registry/global@1#manus"
SURFACE_REF = "l9.surface-registry/global@1#manus-cloud"
UNKNOWN_SIGN_IN_FORM = "UNKNOWN (vendor docs silent)"
FORM_AUTHENTICATION = "OAuth sign-in only; no API key or static bearer is entered"
RETIRED_REASON = (
    "RETIRED: the stdio/HMAC connector draft is retired; Manus uses the hosted OAuth "
    "connector (memory-mcp-connector.json). No file was read or written."
)
ADMISSION_STATES = ("UNBOUND", "BOUND")
UNBOUND_ADMISSION: dict[str, Any] = {"status": "UNBOUND", "evidence": None}


class ConnectorError(ValueError):
    """The onboarding source or the committed connector is unusable."""


def _default_root() -> Path:
    return Path(__file__).resolve().parents[4]


def _secret_forbidden(client: dict[str, Any]) -> bool:
    """True only when the onboarding record forbids a client secret."""
    return client.get("client_secret") == "forbidden"


def onboarding_facts(repo_root: Path) -> dict[str, Any]:
    """Read the Manus client facts from the onboarding contract (data only)."""
    path = repo_root / ONBOARDING_RELATIVE
    try:
        data = yaml.safe_load(path.read_text(encoding="utf-8"))
    except (OSError, yaml.YAMLError) as exc:
        raise ConnectorError(f"{ONBOARDING_RELATIVE} unreadable: {exc}") from exc
    if not isinstance(data, dict):
        raise ConnectorError(f"{ONBOARDING_RELATIVE} must be a mapping")
    issuer = data.get("issuer") or {}
    resource = data.get("resource") or {}
    client = (data.get("clients") or {}).get(REGISTRATION)
    if not isinstance(client, dict):
        raise ConnectorError(f"{ONBOARDING_RELATIVE} has no {REGISTRATION} client")
    facts = {
        "issuer_url": issuer.get("issuer_url"),
        "resource_identifier": resource.get("identifier"),
        "resource_owner": resource.get("owner"),
        "scopes": data.get("scopes"),
        "client_id": client.get("client_id"),
        "client_type": client.get("client_type"),
        "token_endpoint_auth_method": client.get("token_endpoint_auth_method"),
        "grant_types": client.get("grant_types"),
        "pkce": client.get("pkce"),
        "redirect_uris": client.get("redirect_uris"),
    }
    missing = sorted(key for key, value in facts.items() if not value)
    if missing:
        raise ConnectorError(f"{ONBOARDING_RELATIVE} {REGISTRATION} lacks: {', '.join(missing)}")
    # The secret policy is checked in place and never carried into rendered data:
    # a public client has no secret, and nothing secret-named leaves this check.
    if facts["client_type"] != "public" or not _secret_forbidden(client):
        raise ConnectorError(f"{REGISTRATION} must be a public client with client_secret forbidden")
    if facts["pkce"] != "S256" or facts["token_endpoint_auth_method"] != "none":
        raise ConnectorError(f"{REGISTRATION} must use PKCE S256 and no token endpoint auth")
    redirects = facts["redirect_uris"]
    if not isinstance(redirects, list) or len(redirects) != 1:
        raise ConnectorError(f"{REGISTRATION} must declare exactly one redirect URI")
    return facts


def actor_admission_errors(value: Any) -> list[str]:
    """The operator-owned admission flag: UNBOUND, or BOUND with an evidence record."""
    if not isinstance(value, dict) or set(value) != {"status", "evidence"}:
        return ["actor_admission must be exactly {status, evidence}"]
    status, evidence = value["status"], value["evidence"]
    if status not in ADMISSION_STATES:
        return [f"actor_admission.status must be one of {ADMISSION_STATES}"]
    if status == "UNBOUND":
        return [] if evidence is None else ["UNBOUND actor_admission must carry evidence: null"]
    if not isinstance(evidence, dict) or set(evidence) != {"recorded", "reference"}:
        return ["BOUND actor_admission needs evidence {recorded, reference}"]
    errors: list[str] = []
    try:
        _dt.date.fromisoformat(str(evidence["recorded"]))
    except ValueError:
        errors.append("actor_admission.evidence.recorded must be an ISO date")
    reference = evidence["reference"]
    if not isinstance(reference, str) or not reference.strip():
        errors.append("actor_admission.evidence.reference must name the operator record")
    return errors


def readiness(status: str) -> dict[str, Any]:
    """Repository-side readiness for an admission status; live stays UNKNOWN."""
    bound = status == "BOUND"
    return {
        "status": "ACTOR_BOUND_BY_OPERATOR_RECORD" if bound else "READ_ONLY_UNTIL_ACTOR_BOUND",
        "writes": "admitted-by-server-binding" if bound else "refused-by-server",
        "live": "UNKNOWN",
        "installable": True,
        "coding_session_requires_memory": False,
    }


def draft(repo_root: Path, actor_admission: dict[str, Any] | None = None) -> dict[str, Any]:
    """The committed connector, derived from onboarding plus the admission flag."""
    admission = UNBOUND_ADMISSION if actor_admission is None else actor_admission
    errors = actor_admission_errors(admission)
    if errors:
        raise ConnectorError("; ".join(errors))
    facts = onboarding_facts(repo_root)
    return {
        "_l9_meta": {
            "l9_schema": 1,
            "repo": "Quantum-L9/Cursor-Governance",
            "path": (ADAPTER_RELATIVE / CONNECTOR_NAME).as_posix(),
            "layer": "adapter",
            "owner": "memory-control-plane",
            "status": "hosted-native",
            "version": "4.0.0",
            "generated_by": (ADAPTER_RELATIVE / "render_memory_mcp_connector.py").as_posix(),
            "note": (
                "Manus custom MCP server for the hosted Memory resource. Client facts derive "
                "from the onboarding contract; only actor_admission is operator-owned data. "
                "Registration is not authentication, and an unbound actor writes nothing."
            ),
        },
        "name": SERVER_NAME,
        "transport": "streamable-http",
        "resource": {
            "identifier_ref": f"{ONBOARDING_RELATIVE}#resource.identifier",
            "owner": facts["resource_owner"],
            "audience_equals_resource": True,
        },
        "authentication": {
            "mode": "oauth2-authorization-code-pkce",
            "issuer_url": facts["issuer_url"],
            "registration": REGISTRATION,
            "client_type": facts["client_type"],
            "client_id": facts["client_id"],
            "token_endpoint_auth_method": facts["token_endpoint_auth_method"],
            "grant_types": list(facts["grant_types"]),
            "pkce": facts["pkce"],
            "scopes": list(facts["scopes"]),
            "redirect_uri": facts["redirect_uris"][0],
            "client_secret": "forbidden",
            "source": ONBOARDING_RELATIVE,
        },
        "manus_form": {
            "source": MANUS_DOCS,
            "server_name": SERVER_NAME,
            "server_url_ref": f"{ONBOARDING_RELATIVE}#resource.identifier",
            "authentication": FORM_AUTHENTICATION,
            "sign_in_form_shape": UNKNOWN_SIGN_IN_FORM,
        },
        "identity": {
            "actor_ref": ACTOR_REF,
            "surface_ref": SURFACE_REF,
            "registration_is_authentication": False,
        },
        "actor_admission": {"status": admission["status"], "evidence": admission["evidence"]},
        "server_binding": {
            "owner": "Quantum-L9/l9-graphiti-memory",
            "binds": "verified (subject, client_id) pair to actor_ref and surface_ref",
            "written_by": "operator only; never this adapter",
            "unbound_effect": "read-only tools answer; consequential writes are refused",
        },
        "readiness": readiness(admission["status"]),
        "fallback": {
            "stdio": "forbidden",
            "hmac": "forbidden",
            "static_bearer": "forbidden",
            "bridge": "forbidden",
            "operator_cli_as_agent_transport": "forbidden",
            "provider_transport": "forbidden",
        },
    }


def committed(repo_root: Path) -> dict[str, Any]:
    """The committed connector JSON."""
    path = repo_root / ADAPTER_RELATIVE / CONNECTOR_NAME
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise ConnectorError(f"{CONNECTOR_NAME} unreadable: {exc}") from exc
    if not isinstance(data, dict):
        raise ConnectorError(f"{CONNECTOR_NAME} must be a JSON object")
    return data


def drift_errors(repo_root: Path) -> list[str]:
    """Empty when the committed connector equals its rendering."""
    try:
        current = committed(repo_root)
        admission = current.get("actor_admission")
        errors = actor_admission_errors(admission)
        if errors:
            return errors
        expected = draft(repo_root, admission)
    except ConnectorError as exc:
        return [str(exc)]
    if current != expected:
        keys = expected.keys() | current.keys()
        changed = sorted(key for key in keys if current.get(key) != expected.get(key))
        return [f"{CONNECTOR_NAME} drifts from its rendering in: {', '.join(changed)}"]
    text = (repo_root / ADAPTER_RELATIVE / CONNECTOR_NAME).read_text(encoding="utf-8")
    if text != _render_text(expected):
        return [f"{CONNECTOR_NAME} layout differs from its rendering; re-run --write"]
    return []


def form_values(repo_root: Path) -> dict[str, Any]:
    """The documented Manus form fields, with the server URL resolved at runtime."""
    facts = onboarding_facts(repo_root)
    return {
        "source": MANUS_DOCS,
        "server_name": SERVER_NAME,
        "server_url": facts["resource_identifier"],
        "authentication": FORM_AUTHENTICATION,
        "sign_in_form_shape": UNKNOWN_SIGN_IN_FORM,
        "sign_in_client": {
            "issuer_url": facts["issuer_url"],
            "client_id": facts["client_id"],
            "pkce": facts["pkce"],
            "scopes": list(facts["scopes"]),
            "redirect_uri": facts["redirect_uris"][0],
        },
    }


#: Biome owns JSON formatting here (biome.json: 2-space indent, lineWidth 100):
#: objects stay expanded, an array of scalars collapses onto one line when it fits.
LINE_WIDTH = 100


def _format(value: Any, indent: int, prefix_width: int) -> str:
    pad = " " * indent
    if isinstance(value, dict) and value:
        inner = " " * (indent + 2)
        items = [
            f"{inner}{json.dumps(key)}: "
            + _format(item, indent + 2, len(inner) + len(json.dumps(key)) + 2)
            for key, item in value.items()
        ]
        return "{\n" + ",\n".join(items) + "\n" + pad + "}"
    if isinstance(value, list) and value:
        scalar = not any(isinstance(item, (dict, list)) for item in value)
        inline = "[" + ", ".join(json.dumps(item) for item in value) + "]"
        if scalar and prefix_width + len(inline) + 1 <= LINE_WIDTH:
            return inline
        inner = " " * (indent + 2)
        items = [f"{inner}{_format(item, indent + 2, len(inner))}" for item in value]
        return "[\n" + ",\n".join(items) + "\n" + pad + "]"
    return json.dumps(value)


def _render_text(payload: dict[str, Any]) -> str:
    """The exact committed bytes, matching the repository's JSON formatter."""
    return _format(payload, 0, 0) + "\n"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Render and check the Manus Memory connector.")
    parser.add_argument("--repo-root", type=Path, default=_default_root())
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--check", action="store_true", help="Exit 1 on drift (default)")
    mode.add_argument("--write", action="store_true", help="Rewrite the committed connector")
    mode.add_argument("--print-form", action="store_true", help="Print Manus form values")
    for retired in ("--governance", "--authority-file", "--output"):
        parser.add_argument(retired, help="Retired stdio/HMAC flag; refuses, never read")
    args = parser.parse_args(argv)
    if args.governance is not None or args.authority_file is not None or args.output is not None:
        print(RETIRED_REASON, file=sys.stderr)
        return 2
    root = args.repo_root.resolve()
    try:
        if args.print_form:
            sys.stdout.write(_render_text(form_values(root)))
            return 0
        if args.write:
            payload = draft(root, committed(root).get("actor_admission"))
            (root / ADAPTER_RELATIVE / CONNECTOR_NAME).write_text(
                _render_text(payload), encoding="utf-8"
            )
            print(f"wrote {ADAPTER_RELATIVE / CONNECTOR_NAME}", file=sys.stderr)
            return 0
    except ConnectorError as exc:
        print(f"FAIL — {exc}", file=sys.stderr)
        return 1
    errors = drift_errors(root)
    for error in errors:
        print(f"FAIL — {error}", file=sys.stderr)
    if not errors:
        print(f"PASS — {CONNECTOR_NAME} matches its rendering", file=sys.stderr)
    return 1 if errors else 0


if __name__ == "__main__":
    raise SystemExit(main())
