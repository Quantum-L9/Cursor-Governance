#!/usr/bin/env python3
"""Provision one agent surface's machine sign-in to L9-Ops-MCP (operator step).

STATE-CONSUMPTION-CONVERGENCE: Agent -> L9-Ops-MCP -> Gate SDK -> Gate -> State. A surface's
hooks and CLIs sign in to L9-Ops-MCP as that surface's own Auth0 machine client
(``ops/autonomy/state_ops_port.py``). Idempotent, and a DRY RUN unless ``--apply`` is given.
It reuses the Auth0 and Infisical steps of ``provision_memory_hook_principal.py`` and changes
nothing of Memory's:

1. Auth0 (Management API, ``AUTH0_CLIENT_*`` bound through ``capability_bind``): the
   ``non_interactive`` app ``l9-ops-mcp-<surface>`` and its grant on the L9-Ops-MCP audience
   (``agent_transport.ops_mcp.audience`` of ``ops/config/state-binding.json``) with exactly
   ``state:read`` and ``state:write``.
2. Infisical, as this machine's identity: the client id and secret in project
   ``cursor-governance`` (prod, ``/``) under the names ``state-binding.json`` gives the surface.
3. Verification: a client-credentials token against that audience (HTTP status only).
   L9-Ops-MCP is never called.

It writes nothing to L9-Ops-MCP's own Infisical project. It prints the binding row that
project's ``L9_OPS_PRINCIPALS_JSON`` needs (ids only); that row and the surface's State signing
key go in with the L9-Ops-MCP deploy, because the running release reads them at start.

It never rotates: an existing app whose secret is not stored STOPS (exit 3). Output is names,
HTTP statuses and the last four characters of a client id; the binding row is printed only
with ``--show-binding``.
"""

from __future__ import annotations

import argparse
import json
import sys
import urllib.parse
from dataclasses import dataclass
from pathlib import Path
from typing import Any

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
for _path in (HERE, REPO / "ops" / "lib"):
    if str(_path) not in sys.path:
        sys.path.insert(0, str(_path))

import provision_memory_hook_principal as base  # noqa: E402

SCOPES = ["state:read", "state:write"]
BINDING = REPO / "ops" / "config" / "state-binding.json"
#: The surface each actor's unattended processes run on (L9-Ops-MCP ``STATE_SURFACES``).
SURFACE_OF = {"claude-code": "claude-code-web", "cursor": "cursor-ide", "manus": "manus-cloud"}


@dataclass(frozen=True)
class Surface:
    actor: str
    audience: str
    id_name: str
    secret_name: str

    @property
    def app_name(self) -> str:
        return f"l9-ops-mcp-{self.actor}"


def load_surface(actor: str, binding: Path = BINDING) -> Surface:
    settings = json.loads(binding.read_text(encoding="utf-8"))["agent_transport"]["ops_mcp"]
    entry = settings["surfaces"].get(actor)
    if entry is None or actor not in SURFACE_OF:
        raise base.Stop(f"state-binding.json names no L9-Ops-MCP sign-in for {actor!r}")
    return Surface(
        actor=actor,
        audience=str(settings["audience"]),
        id_name=str(entry["client_id_vault_name"]),
        secret_name=str(entry["client_secret_vault_name"]),
    )


def binding_row(surface: Surface, client_id: str) -> dict[str, str]:
    """The row ``L9_OPS_PRINCIPALS_JSON`` (schema v2) needs for this machine client."""
    return {
        "subject": f"{client_id}@clients",
        "client_id": client_id,
        "actor": surface.actor,
        "surface": SURFACE_OF[surface.actor],
        "grant": "machine",
    }


@dataclass
class SurfaceProvisioner(base.Provisioner):
    surface: Surface | None = None
    show_binding: bool = False

    def _surface(self) -> Surface:
        assert self.surface is not None
        return self.surface

    def find_app(self, token: str) -> str | None:
        name, page = self._surface().app_name, 0
        while True:
            query = urllib.parse.urlencode(
                {
                    "fields": "client_id,name",
                    "include_fields": "true",
                    "per_page": "100",
                    "page": str(page),
                }
            )
            status, body = self._api(token, "GET", f"/api/v2/clients?{query}")
            if status != 200 or not isinstance(body, list):
                raise base.Stop(f"Auth0 client listing failed (HTTP {status})", base.EXIT_FAILED)
            for client in body:
                if isinstance(client, dict) and client.get("name") == name:
                    return str(client.get("client_id") or "") or None
            if len(body) < 100:
                return None
            page += 1

    def create_app(self, token: str) -> tuple[str, str]:
        name = self._surface().app_name
        status, body = self._api(
            token,
            "POST",
            "/api/v2/clients",
            {
                "name": name,
                "app_type": "non_interactive",
                "grant_types": ["client_credentials"],
                "token_endpoint_auth_method": "client_secret_post",
            },
        )
        self.log(f"auth0 create app {name}: HTTP {status}")
        if status not in (200, 201) or not isinstance(body, dict):
            raise base.Stop(f"Auth0 refused to create {name} (HTTP {status})", base.EXIT_FAILED)
        return str(body["client_id"]), str(body["client_secret"])

    def ensure_grant(self, token: str, client_id: str) -> None:
        audience = self._surface().audience
        query = urllib.parse.urlencode({"client_id": client_id, "audience": audience})
        status, body = self._api(token, "GET", f"/api/v2/client-grants?{query}")
        if status != 200 or not isinstance(body, list):
            raise base.Stop(f"Auth0 client-grant listing failed (HTTP {status})", base.EXIT_FAILED)
        held: Any = next(
            (g for g in body if isinstance(g, dict) and g.get("audience") == audience), None
        )
        if held is not None:
            if sorted(held.get("scope") or []) != SCOPES:
                raise base.Stop(
                    "the grant on the L9-Ops-MCP audience exists with other permissions; "
                    "changing it is an operator decision"
                )
            self.log("auth0 grant on the L9-Ops-MCP audience: present")
            return
        self.changes.append("auth0 grant")
        if not self.apply:
            self.log(f"auth0 grant on the L9-Ops-MCP audience: absent, would create {SCOPES}")
            return
        status, _ = self._api(
            token,
            "POST",
            "/api/v2/client-grants",
            {"client_id": client_id, "audience": audience, "scope": SCOPES},
        )
        self.log(f"auth0 create grant {SCOPES}: HTTP {status}")
        if status not in (200, 201):
            raise base.Stop(f"Auth0 refused the grant (HTTP {status})", base.EXIT_FAILED)

    def run(self) -> int:
        surface = self._surface()
        mode = "APPLY" if self.apply else "DRY RUN (no change; --apply to provision)"
        self.log(f"provision {surface.app_name}: {mode}")
        project, label = self.targets.cg_project, "cursor-governance"
        token = self.management_token()
        client_id = self.find_app(token)
        client_secret: str | None = None
        if client_id:
            self.log(f"auth0 app {surface.app_name}: present, client_id {base.last4(client_id)}")
            client_secret = self.stored(project, label, surface.secret_name)
            if client_secret is None:
                raise base.Stop(
                    f"{surface.app_name} exists but {label}/{base.ENVIRONMENT} holds no "
                    f"{surface.secret_name}: rotating its secret is an operator decision"
                )
        elif self.apply:
            client_id, client_secret = self.create_app(token)
            self.changes.append("auth0 app")
            self.log(f"auth0 app {surface.app_name}: created, client_id {base.last4(client_id)}")
        else:
            self.changes.append("auth0 app")
            self.log(f"auth0 app {surface.app_name}: absent, would create")
        if client_id:
            self.ensure_grant(token, client_id)
        else:
            self.changes.append("auth0 grant")
            self.log(f"auth0 grant on the L9-Ops-MCP audience: would create {SCOPES}")
        self.ensure_secret(project, label, surface.id_name, client_id)
        self.ensure_secret(project, label, surface.secret_name, client_secret)
        if client_id and client_secret:
            status = self.http(
                "POST",
                f"{self.base}/oauth/token",
                {"Content-Type": "application/x-www-form-urlencoded"},
                self._form(
                    {
                        "grant_type": "client_credentials",
                        "client_id": client_id,
                        "client_secret": client_secret,
                        "audience": surface.audience,
                    }
                ),
            )[0]
            self.log(f"{surface.app_name} client-credentials token: HTTP {status}")
            if status != 200:
                raise base.Stop("the token request did not return 200", base.EXIT_FAILED)
        if client_id and self.show_binding:
            row = json.dumps(binding_row(surface, client_id), sort_keys=True)
            self.log(f"binding row for L9-Ops-MCP L9_OPS_PRINCIPALS_JSON (ids, no secret): {row}")
        self.log(
            f"done: {'applied' if self.apply else 'would change'} "
            f"{', '.join(self.changes) or 'nothing (already provisioned)'}"
        )
        return base.EXIT_OK


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0])
    parser.add_argument("--surface", required=True, choices=sorted(SURFACE_OF))
    parser.add_argument("--apply", action="store_true", help="make the changes (default: dry run)")
    parser.add_argument(
        "--show-binding", action="store_true", help="print the binding row (client id, no secret)"
    )
    args = parser.parse_args(argv)
    try:
        import capability_bind as cb  # noqa: PLC0415

        domain, mgmt_id, mgmt_secret = (cb.bind(name) for name in base.MANAGEMENT_NAMES)
        if not (domain and mgmt_id and mgmt_secret):
            missing = [n for n in base.MANAGEMENT_NAMES if not cb.bind_status(n).get("bound")]
            raise base.Stop(
                f"Auth0 management credentials do not bind: {missing}", base.EXIT_FAILED
            )
        domain = domain.strip().removeprefix("https://").rstrip("/")
        targets = base.load_targets()
        return SurfaceProvisioner(
            targets=targets,
            domain=domain,
            management_id=mgmt_id,
            management_secret=mgmt_secret,
            http=base.https_json(domain),
            infisical=base.infisical_as_this_identity(),
            apply=args.apply,
            surface=load_surface(args.surface),
            show_binding=args.show_binding,
        ).run()
    except base.Stop as stop:
        print(f"STOP: {stop}", file=sys.stderr)
        return stop.code


if __name__ == "__main__":
    raise SystemExit(main())
