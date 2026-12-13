#!/usr/bin/env python3
"""Derive the hosted Memory operator grants from the L9 repository registry (operator step).

Every operator-bound OAuth subject of the hosted ``MemoryService`` (the keys of
``L9_MEMORY_OAUTH_ACTORS_JSON`` in Infisical project ``l9-graphite-memory``,
``prod``, ``/``) is granted read and write on ``@l9-repositories`` — the
derived token l9-graphiti-memory expands from the ``Quantum-L9/.github``
repository registry projection (ADR-107). No namespace list is typed here:
admitting a repository to the org registry reaches the subject once the
projection is re-released. ``promote_namespaces`` and ``roles`` are kept.

A DRY RUN unless ``--apply`` is given. Idempotent. Output is namespace names,
counts, HTTP statuses and the last six characters of a subject — never a
secret value, token or whole grant document.

Ordering guard (fail closed). A release older than ADR-107 accepts the token,
matches it literally against no namespace and silently denies the subject
every repository (l9-graphiti-memory RUNBOOK, "Hosted Memory on C1"). So
``--apply`` writes only when one of these holds:

* the live service's public ``/healthz`` reports ``package_version`` at least
  :data:`MIN_DERIVED_RELEASE` (a redeploy then picks the grant up); or
* ``--ahead-of-release`` is given and the deployment profile on
  ``Quantum-L9/l9-graphiti-memory@main`` admits only release tags at least
  :data:`MIN_DERIVED_RELEASE`, so the next deploy cannot be an older release.

An existing grant entry that is neither a registry repository id nor a known
legacy namespace of one is an *extra*. Extras are never dropped silently:
``--apply`` stops until ``--keep-extra`` (append them after the token) or
``--drop-extra`` names the decision.

``--native-clients`` runs the second operator step this module owns for the same
subjects instead: the pending native OAuth clients of
``ops/config/memory-auth0-onboarding.yaml`` (Auth0 application + user-lane grant)
and the operator subject's ``L9_MEMORY_OAUTH_ACTORS_JSON`` bindings
(:class:`NativeClientProvisioner`). Same contract: dry run unless ``--apply``,
existing bindings kept byte-for-byte, no value printed. It lives here, not under
``ops/memory``, because it talks to Auth0 and Infisical and the memory path
imports no network transport (``tests/ops/memory/test_transport_boundary.py``).
"""

from __future__ import annotations

import argparse
import copy
import json
import re
import sys
import urllib.error
import urllib.parse
import urllib.request
from collections.abc import Callable, Iterable, Mapping
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
for _path in (HERE, REPO / "ops" / "lib"):
    if str(_path) not in sys.path:
        sys.path.insert(0, str(_path))

if str(REPO) not in sys.path:
    sys.path.append(str(REPO))

from provision_memory_hook_principal import (  # noqa: E402
    ENVIRONMENT,
    EXIT_FAILED,
    EXIT_FORBIDDEN,
    EXIT_OK,
    MANAGEMENT_NAMES,
    SECRET_PATH,
    Http,
    Infisical,
    Stop,
    https_json,
    infisical_as_this_identity,
    last4,
    load_targets,
)

from ops.memory import auth0_native_oauth as oauth  # noqa: E402

GRANTS_NAME = "L9_MEMORY_OAUTH_GRANTS_JSON"
ACTORS_NAME = "L9_MEMORY_OAUTH_ACTORS_JSON"
TOKEN = "@l9-repositories"
ORG_NAMESPACE = "quantum-l9"
DESIRED = (ORG_NAMESPACE, TOKEN)
DERIVED_FIELDS = ("read_namespaces", "write_namespaces")
#: First release carrying ADR-107 (derived token) and ADR-108 (hook principal).
MIN_DERIVED_RELEASE = (3, 1, 0)
MEMORY_REPO = "Quantum-L9/l9-graphiti-memory"
PROFILE_PATH = ".l9/deployment.yaml"
REGISTRY = Path("semantics/repository_registry.yaml")
GROUP_REGISTRY = REPO / "ops" / "graphiti" / "group_registry.yaml"
DEFAULT_AUTHORITY = Path.home() / ".l9" / "authority" / ".github"

#: ``() -> package_version string or None``
VersionProbe = Callable[[], str | None]
#: ``() -> admitted source refs of the deployment profile on main``
ProfileProbe = Callable[[], list[str]]


def parse_version(text: str | None) -> tuple[int, int, int] | None:
    match = re.fullmatch(r"v?(\d+)\.(\d+)\.(\d+)", (text or "").strip())
    return tuple(int(part) for part in match.groups()) if match else None  # type: ignore[return-value]


def suffix(subject: str) -> str:
    return f"…{subject[-6:]}"


def registry_namespaces(authority: Path, group_registry: Path = GROUP_REGISTRY) -> frozenset[str]:
    """Registry ids plus the legacy namespaces this repository records for them.

    Only the org registry decides membership; ``group_registry.yaml`` is read
    for ``legacy_namespaces`` of entries the registry already names, nothing else.
    """
    import yaml  # noqa: PLC0415

    path = authority / REGISTRY
    try:
        registry = yaml.safe_load(path.read_text(encoding="utf-8"))
    except OSError as exc:
        raise Stop(
            f"authority registry unreadable at {path}: {type(exc).__name__}", EXIT_FAILED
        ) from exc
    ids = {str(entry["id"]) for entry in registry.get("repositories") or [] if entry.get("id")}
    if not ids:
        raise Stop(
            "authority registry names no repository; refusing to derive from nothing", EXIT_FAILED
        )
    legacy: set[str] = set()
    repos = (yaml.safe_load(group_registry.read_text(encoding="utf-8")) or {}).get("repos") or {}
    for repo_id, entry in repos.items():
        if repo_id in ids and isinstance(entry, Mapping):
            legacy.update(str(name) for name in entry.get("legacy_namespaces") or [])
    return frozenset(ids | legacy)


def derive(
    current: Iterable[str], covered: frozenset[str], keep_extra: bool
) -> tuple[list[str], list[str]]:
    """``(desired, extras)`` for one grant field."""

    extras = [ns for ns in current if ns not in DESIRED and ns not in covered]
    return [*DESIRED, *(extras if keep_extra else [])], extras


@dataclass
class Provisioner:
    project: str
    infisical: Infisical
    covered: frozenset[str]
    live_version: VersionProbe
    profile_refs: ProfileProbe
    apply: bool
    ahead_of_release: bool = False
    keep_extra: bool = False
    drop_extra: bool = False
    log: Callable[[str], None] = print
    changes: list[str] = field(default_factory=list)

    def read(self, name: str) -> dict[str, Any]:
        query = urllib.parse.urlencode(
            {
                "workspaceId": self.project,
                "environment": ENVIRONMENT,
                "secretPath": SECRET_PATH,
                "viewSecretValue": "true",
                "include_imports": "false",
            }
        )
        status, body = self.infisical("GET", f"/api/v3/secrets/raw/{name}?{query}", None)
        if status == 403:
            raise Stop(
                f"Infisical 403 reading {name} in l9-graphite-memory/{ENVIRONMENT}", EXIT_FORBIDDEN
            )
        secret = body.get("secret") if status == 200 and isinstance(body, dict) else None
        value = secret.get("secretValue") if isinstance(secret, dict) else None
        if not value:
            raise Stop(
                f"l9-graphite-memory/{ENVIRONMENT} {name} is absent (HTTP {status})", EXIT_FAILED
            )
        try:
            parsed = json.loads(value)
        except ValueError as exc:
            raise Stop(f"{name} is not JSON; not rewritten", EXIT_FAILED) from exc
        if not isinstance(parsed, dict):
            raise Stop(f"{name} is not a JSON object; not rewritten", EXIT_FAILED)
        return parsed

    def release_guard(self) -> None:
        version = self.live_version()
        live = parse_version(version)
        if live is not None and live >= MIN_DERIVED_RELEASE:
            self.log(f"live service package_version {version}: carries {TOKEN}")
            return
        floor = ".".join(map(str, MIN_DERIVED_RELEASE))
        if not self.ahead_of_release:
            raise Stop(
                f"live service package_version {version or 'UNKNOWN'} predates {floor}; "
                f"it would read "
                f"{TOKEN} literally and deny every repository. Deploy v{floor} first, or pass "
                "--ahead-of-release once the deployment profile admits only it"
            )
        refs = self.profile_refs()
        versions = [parse_version(ref.rsplit("/", 1)[-1]) for ref in refs]
        if not refs or any(v is None or v < MIN_DERIVED_RELEASE for v in versions):
            raise Stop(
                f"--ahead-of-release: {MEMORY_REPO}@main {PROFILE_PATH} "
                f"admits {refs or 'nothing'}; "
                f"every admitted ref must be v{floor} or later"
            )
        self.log(f"ahead of release: live {version or 'UNKNOWN'}, profile admits only {refs}")

    def run(self) -> int:
        mode = "APPLY" if self.apply else "DRY RUN (no change; --apply to write)"
        self.log(f"derive operator grants: {mode}")
        self.log(f"org registry namespaces (incl. legacy): {len(self.covered)}")
        subjects = sorted(self.read(ACTORS_NAME))
        if not subjects:
            raise Stop(f"{ACTORS_NAME} binds no operator subject; nothing to derive", EXIT_FAILED)
        grants = self.read(GRANTS_NAME)
        desired = dict(grants)
        all_extras: list[str] = []
        for subject in subjects:
            grant = dict(grants.get(subject) or {})
            for name in DERIVED_FIELDS:
                current = [str(ns) for ns in grant.get(name) or []]
                new, extras = derive(current, self.covered, self.keep_extra)
                all_extras.extend(f"{suffix(subject)} {name}: {ns}" for ns in extras)
                if current != new:
                    self.changes.append(f"{suffix(subject)} {name}")
                    self.log(f"{suffix(subject)} {name}: {len(current)} typed -> {new}")
                else:
                    self.log(f"{suffix(subject)} {name}: already {new}")
                grant[name] = new
            grant.setdefault("promote_namespaces", [])
            grant.setdefault("roles", [])
            desired[subject] = grant
        for extra in all_extras:
            self.log(f"extra (not an org registry namespace): {extra}")
        if not self.changes:
            self.log("done: nothing to change (already derived)")
            return EXIT_OK
        if not self.apply:
            self.log(f"done: would change {', '.join(self.changes)}")
            return EXIT_OK
        if all_extras and not (self.keep_extra or self.drop_extra):
            raise Stop("extras present: pass --keep-extra or --drop-extra")
        self.release_guard()
        status, body = self.infisical(
            "PATCH",
            f"/api/v4/secrets/{urllib.parse.quote(GRANTS_NAME, safe='')}",
            {
                "projectId": self.project,
                "environment": ENVIRONMENT,
                "secretPath": SECRET_PATH,
                "secretValue": json.dumps(desired, separators=(",", ":"), sort_keys=True),
            },
        )
        if status == 403:
            raise Stop(f"Infisical 403 writing {GRANTS_NAME}", EXIT_FORBIDDEN)
        if status == 200 and isinstance(body, dict) and "approval" in body:
            raise Stop(f"{GRANTS_NAME}: a secret approval was requested; not written yet")
        if status not in {200, 201}:
            raise Stop(f"Infisical refused {GRANTS_NAME} (HTTP {status})", EXIT_FAILED)
        where = f"l9-graphite-memory/{ENVIRONMENT}{SECRET_PATH}"
        self.log(f"infisical {where} {GRANTS_NAME}: updated HTTP {status}")
        self.log("done: applied — a redeploy of the memory service loads it")
        return EXIT_OK


# --- native OAuth clients and their actor bindings (--native-clients) -------
#
# For every registration in ``oauth.PENDING_REGISTRATIONS`` (``codex-native``,
# ``gemini-native``, ``chatgpt-account-connector``): the public PKCE Auth0 application declared in
# ``ops/config/memory-auth0-onboarding.yaml`` and its ``subject_type: user``
# grant on the Memory API (a grant without ``subject_type`` lands in the
# machine-to-machine lane and cannot authorize a login), through the
# Cursor-Governance management client (``AUTH0_CLIENT_*``). Then the operator
# subject's ``L9_MEMORY_OAUTH_ACTORS_JSON`` bindings for ``manus-native``,
# ``codex-native``, ``gemini-native`` and ``chatgpt-account-connector``: every
# existing binding kept unchanged,
# a conflicting one stops instead of being overwritten. A named step removes
# the manus-native ``client``-lane (machine-to-machine) grant on the Memory API,
# only while its ``user`` lane stays. A dry run issues GET requests only (plus
# the management token request).

IDENTITY_PATH = REPO / "generated" / "governance" / "canonical_identity.yaml"
ACTOR_PREFIX = "l9.actor-registry/global@1#"
SURFACE_PREFIX = "l9.surface-registry/global@1#"
#: Registration -> (actor id, surface id). Surfaces from canonical_identity.yaml.
ACTOR_BINDINGS: dict[str, tuple[str, str]] = {
    "manus-native": ("manus", "manus-cloud"),
    "codex-native": ("codex", "codex-cli"),
    "gemini-native": ("gemini", "gemini-cli"),
    "chatgpt-account-connector": ("chatgpt", "chatgpt-web"),
}
#: Registrations whose binding identifies the operator subject today.
OPERATOR_ANCHORS = ("cursor-native", "claude-account-connector")
#: Auth0 application names, after the existing "L9 Memory - Cursor Native".
APP_NAMES = {
    "codex-native": "L9 Memory - Codex Native",
    "gemini-native": "L9 Memory - Gemini Native",
    "chatgpt-account-connector": "L9 Memory - ChatGPT Account Connector",
}
#: Mirrors the live cursor-native native public client (rotating, expiring).
REFRESH_TOKEN = {
    "rotation_type": "rotating",
    "expiration_type": "expiring",
    "infinite_token_lifetime": False,
    "token_lifetime": 2592000,
    "idle_token_lifetime": 1296000,
    "leeway": 0,
}
APP_FIELDS = "client_id,name,app_type,token_endpoint_auth_method,grant_types,callbacks"


def app_spec(name: str, client: Mapping[str, Any]) -> dict[str, Any]:
    """The Auth0 ``POST /api/v2/clients`` body for one declared registration."""

    return {
        "name": APP_NAMES[name],
        "app_type": client["app_type"],
        "token_endpoint_auth_method": client["token_endpoint_auth_method"],
        "grant_types": list(client["grant_types"]),
        "callbacks": list(client["redirect_uris"]),
        "is_first_party": True,
        "oidc_conformant": True,
        "jwt_configuration": {"alg": "RS256"},
        "refresh_token": dict(REFRESH_TOKEN),
    }


def canonical_identity_ids(path: Path = IDENTITY_PATH) -> tuple[frozenset[str], frozenset[str]]:
    """Current actor and surface ids of the canonical identity projection."""

    import yaml  # noqa: PLC0415

    loaded = yaml.safe_load(path.read_text(encoding="utf-8")) or {}

    def current(key: str) -> frozenset[str]:
        return frozenset(
            str(entry["id"])
            for entry in loaded.get(key) or []
            if isinstance(entry, dict) and entry.get("status") == "current"
        )

    return current("actors"), current("surfaces")


def native_binding_for(name: str) -> dict[str, str]:
    actor, surface = ACTOR_BINDINGS[name]
    return {"actor_ref": f"{ACTOR_PREFIX}{actor}", "surface_ref": f"{SURFACE_PREFIX}{surface}"}


@dataclass
class NativeClientProvisioner:
    onboarding: Mapping[str, Any]
    domain: str
    management_id: str
    management_secret: str
    http: Http
    infisical: Infisical
    memory_project: str
    actors: frozenset[str]
    surfaces: frozenset[str]
    apply: bool
    log: Callable[[str], None] = print
    changes: list[str] = field(default_factory=list)

    # -- Auth0 ---------------------------------------------------------------
    @property
    def base(self) -> str:
        return f"https://{self.domain}"

    @property
    def audience(self) -> str:
        return str(self.onboarding["resource"]["identifier"])

    def management_token(self) -> str:
        status, body = self.http(
            "POST",
            f"{self.base}/oauth/token",
            {"Content-Type": "application/x-www-form-urlencoded"},
            urllib.parse.urlencode(
                {
                    "grant_type": "client_credentials",
                    "client_id": self.management_id,
                    "client_secret": self.management_secret,
                    "audience": f"{self.base}/api/v2/",
                }
            ).encode("ascii"),
        )
        self.log(f"auth0 management token: HTTP {status}")
        token = body.get("access_token") if isinstance(body, dict) else None
        if status != 200 or not isinstance(token, str):
            raise Stop(f"Auth0 management token refused (HTTP {status})", EXIT_FAILED)
        return token

    def _api(self, token: str, method: str, path: str, payload: Any = None) -> tuple[int, Any]:
        if method != "GET" and not self.apply:
            raise Stop(f"dry run attempted {method} {path.split('?')[0]}", EXIT_FAILED)
        headers = {"Authorization": f"Bearer {token}", "Accept": "application/json"}
        data = None
        if payload is not None:
            headers["Content-Type"] = "application/json"
            data = json.dumps(payload).encode("utf-8")
        return self.http(method, f"{self.base}{path}", headers, data)

    def list_apps(self, token: str) -> list[dict[str, Any]]:
        apps: list[dict[str, Any]] = []
        page = 0
        while True:
            query = urllib.parse.urlencode(
                {"fields": APP_FIELDS, "include_fields": "true", "per_page": "100", "page": page}
            )
            status, body = self._api(token, "GET", f"/api/v2/clients?{query}")
            if status != 200 or not isinstance(body, list):
                raise Stop(f"Auth0 client listing failed (HTTP {status})", EXIT_FAILED)
            apps.extend(item for item in body if isinstance(item, dict))
            if len(body) < 100:
                return apps
            page += 1

    def ensure_app(self, token: str, name: str, apps: list[dict[str, Any]]) -> str | None:
        client = self.onboarding["clients"][name]
        declared = client.get("client_id") or None
        spec = app_spec(name, client)
        matches = [
            app
            for app in apps
            if (declared and app.get("client_id") == declared)
            or (not declared and app.get("name") == spec["name"])
        ]
        if len(matches) > 1:
            raise Stop(f"auth0: {len(matches)} applications named {spec['name']!r}")
        if declared and not matches:
            raise Stop(f"auth0: declared {name} client {last4(declared)} does not exist")
        if matches:
            app = matches[0]
            drift = [
                key
                for key in ("app_type", "token_endpoint_auth_method", "grant_types", "callbacks")
                if app.get(key) != spec[key]
            ]
            client_id = str(app.get("client_id") or "")
            if drift:
                raise Stop(f"auth0 {name} {last4(client_id)} differs from the declaration: {drift}")
            self.log(f"auth0 app {name}: present, client_id {last4(client_id)}")
            if not declared:
                self.log(f"onboarding {name}.client_id: unset — record {last4(client_id)}")
            return client_id
        self.changes.append(f"auth0 app {name}")
        if not self.apply:
            shape = {key: spec[key] for key in ("name", "app_type", "token_endpoint_auth_method")}
            self.log(
                f"auth0 app {name}: absent — would create {json.dumps(shape)}, "
                f"grant_types {spec['grant_types']}, callbacks {spec['callbacks']}, "
                "no client secret used (public PKCE)"
            )
            return None
        status, body = self._api(token, "POST", "/api/v2/clients", spec)
        self.log(f"auth0 create app {name}: HTTP {status}")
        if status not in (200, 201) or not isinstance(body, dict) or not body.get("client_id"):
            raise Stop(f"Auth0 refused to create {name} (HTTP {status})", EXIT_FAILED)
        client_id = str(body["client_id"])
        # Client ids are public; the onboarding file records them in full.
        self.log(f"auth0 app {name}: created — record client_id {client_id} in onboarding")
        return client_id

    def ensure_user_grant(self, token: str, name: str, client_id: str | None) -> None:
        grant = {"subject_type": "user", "scope": list(oauth.SCOPES)}
        if client_id is None:
            self.changes.append(f"auth0 grant {name}")
            self.log(f"auth0 grant {name}: would create with the new app {json.dumps(grant)}")
            return
        query = urllib.parse.urlencode({"client_id": client_id, "audience": self.audience})
        status, body = self._api(token, "GET", f"/api/v2/client-grants?{query}")
        if status != 200 or not isinstance(body, list):
            raise Stop(f"Auth0 client-grant listing failed (HTTP {status})", EXIT_FAILED)
        lanes = sorted(
            str(g.get("subject_type") or "client")
            for g in body
            if isinstance(g, dict) and g.get("audience") == self.audience
        )
        if "user" in lanes:
            self.log(f"auth0 grant {name}: user lane present (lanes {lanes})")
            return
        self.changes.append(f"auth0 grant {name}")
        if not self.apply:
            self.log(f"auth0 grant {name}: lanes {lanes} — would create {json.dumps(grant)}")
            return
        status, _ = self._api(
            token,
            "POST",
            "/api/v2/client-grants",
            {"client_id": client_id, "audience": self.audience, **grant},
        )
        self.log(f"auth0 create grant {name} (subject_type user): HTTP {status}")
        if status not in (200, 201):
            raise Stop(f"Auth0 refused the {name} grant (HTTP {status})", EXIT_FAILED)

    def remove_client_lane_grants(self, token: str, name: str, client_id: str) -> None:
        """Delete the machine-to-machine grants of a public login client on the Memory API.

        A public PKCE client authorizes a person through its ``user`` lane; a
        ``client`` lane (client credentials) on the same API serves no login and
        lets the app mint userless tokens. Removed only while a user lane stays.
        """

        step = f"remove {name} client-lane grant"
        query = urllib.parse.urlencode({"client_id": client_id, "audience": self.audience})
        status, body = self._api(token, "GET", f"/api/v2/client-grants?{query}")
        if status != 200 or not isinstance(body, list):
            raise Stop(f"Auth0 client-grant listing failed (HTTP {status})", EXIT_FAILED)
        on_api = [
            g
            for g in body
            if isinstance(g, dict)
            and g.get("audience") == self.audience
            and g.get("client_id") == client_id
        ]
        client_lane = [g for g in on_api if str(g.get("subject_type") or "client") == "client"]
        if not client_lane:
            self.log(f"{step}: none present")
            return
        if not any(g.get("subject_type") == "user" for g in on_api):
            raise Stop(f"{step}: {name} has no user-lane grant; removal would end its login")
        for grant in client_lane:
            grant_id = str(grant.get("id") or "")
            if not grant_id:
                raise Stop(f"{step}: a client-lane grant carries no id", EXIT_FAILED)
            shape = f"grant {last4(grant_id)} (subject_type client, scope {grant.get('scope')})"
            self.changes.append(step)
            if not self.apply:
                self.log(f"{step}: would delete {shape}")
                continue
            quoted = urllib.parse.quote(grant_id, safe="")
            status, _ = self._api(token, "DELETE", f"/api/v2/client-grants/{quoted}")
            self.log(f"{step}: delete {shape}: HTTP {status}")
            if status not in (200, 204):
                raise Stop(f"Auth0 refused to delete the {name} client-lane grant", EXIT_FAILED)

    # -- Infisical -----------------------------------------------------------
    def read_actors(self) -> tuple[str, dict[str, Any]]:
        query = urllib.parse.urlencode(
            {
                "workspaceId": self.memory_project,
                "environment": ENVIRONMENT,
                "secretPath": SECRET_PATH,
                "viewSecretValue": "true",
                "include_imports": "false",
            }
        )
        status, body = self.infisical("GET", f"/api/v3/secrets/raw/{ACTORS_NAME}?{query}", None)
        if status == 403:
            raise Stop(f"Infisical 403 reading {ACTORS_NAME}", EXIT_FORBIDDEN)
        secret = body.get("secret") if status == 200 and isinstance(body, dict) else None
        raw = secret.get("secretValue") if isinstance(secret, dict) else None
        if not raw:
            raise Stop(f"{ACTORS_NAME} is absent (HTTP {status})", EXIT_FAILED)
        try:
            parsed = json.loads(raw)
        except ValueError as exc:
            raise Stop(f"{ACTORS_NAME} is not JSON; not rewritten", EXIT_FAILED) from exc
        if not isinstance(parsed, dict) or not all(isinstance(v, dict) for v in parsed.values()):
            raise Stop(f"{ACTORS_NAME} is not a subject -> client map; not rewritten", EXIT_FAILED)
        return str(raw), parsed

    def operator_subject(self, actors: Mapping[str, Mapping[str, Any]]) -> str:
        anchors = {
            str(self.onboarding["clients"][name].get("client_id") or "")
            for name in OPERATOR_ANCHORS
        } - {""}
        subjects = [s for s, clients in actors.items() if anchors & set(clients)]
        if len(subjects) != 1:
            raise Stop(
                f"{ACTORS_NAME}: {len(subjects)} subjects bind the operator anchors; "
                "the operator subject is ambiguous"
            )
        return subjects[0]

    def plan_actors(
        self, actors: dict[str, Any], client_ids: Mapping[str, str | None]
    ) -> tuple[dict[str, Any], list[str]]:
        desired = copy.deepcopy(actors)
        subject = self.operator_subject(actors)
        bindings = desired[subject]
        pending: list[str] = []
        for name in ACTOR_BINDINGS:
            actor, surface = ACTOR_BINDINGS[name]
            if actor not in self.actors or surface not in self.surfaces:
                raise Stop(f"{actor}/{surface} is not a current canonical actor/surface")
            client_id = client_ids.get(name)
            target = native_binding_for(name)
            label = f"{suffix(subject)} {name}"
            if client_id is None:
                pending.append(name)
                self.changes.append(f"actor binding {name}")
                self.log(f"{label} (client pending): would bind {actor} on {surface}")
                continue
            current = bindings.get(client_id)
            if current == target:
                self.log(f"{label} {last4(client_id)}: already bound to {actor} on {surface}")
                continue
            if current is not None:
                raise Stop(f"{label} {last4(client_id)} is bound to another actor; not overwritten")
            bindings[client_id] = target
            self.changes.append(f"actor binding {name}")
            self.log(f"{label} {last4(client_id)}: absent — would bind {actor} on {surface}")
        for subj, clients in actors.items():
            for client_id, value in clients.items():
                if desired[subj][client_id] != value:
                    raise Stop("an existing actor binding would change; refusing", EXIT_FAILED)
        kept = sum(len(clients) for clients in actors.values())
        self.log(f"{ACTORS_NAME}: {kept} existing binding(s) kept unchanged")
        return desired, pending

    def write_actors(self, desired: Mapping[str, Any]) -> None:
        status, body = self.infisical(
            "PATCH",
            f"/api/v4/secrets/{urllib.parse.quote(ACTORS_NAME, safe='')}",
            {
                "projectId": self.memory_project,
                "environment": ENVIRONMENT,
                "secretPath": SECRET_PATH,
                "secretValue": json.dumps(desired, separators=(",", ":"), sort_keys=True),
            },
        )
        if status == 403:
            raise Stop(f"Infisical 403 writing {ACTORS_NAME}", EXIT_FORBIDDEN)
        if status == 200 and isinstance(body, dict) and "approval" in body:
            raise Stop(f"{ACTORS_NAME}: a secret approval was requested; not written yet")
        if status not in (200, 201):
            raise Stop(f"Infisical refused {ACTORS_NAME} (HTTP {status})", EXIT_FAILED)
        self.log(
            f"infisical l9-graphite-memory/{ENVIRONMENT}{SECRET_PATH} {ACTORS_NAME}: HTTP {status}"
        )

    # -- the run ------------------------------------------------------------
    def run(self) -> int:
        mode = "APPLY" if self.apply else "DRY RUN (no change; --apply to provision)"
        self.log(f"native Memory OAuth clients: {mode}")
        verdict = oauth.validate_onboarding(self.onboarding)
        if verdict["status"] != "bound":
            raise Stop(
                f"onboarding is {verdict['status']}: {verdict['errors'] or verdict['binding_gaps']}"
            )
        token = self.management_token()
        apps = self.list_apps(token)
        client_ids: dict[str, str | None] = {
            "manus-native": str(self.onboarding["clients"]["manus-native"]["client_id"])
        }
        for name in oauth.PENDING_REGISTRATIONS:
            client_ids[name] = self.ensure_app(token, name, apps)
            self.ensure_user_grant(token, name, client_ids[name])
        self.ensure_user_grant(token, "manus-native", client_ids["manus-native"])
        self.remove_client_lane_grants(token, "manus-native", str(client_ids["manus-native"]))
        raw, actors = self.read_actors()
        canonical = json.dumps(actors, separators=(",", ":"), sort_keys=True) == raw
        self.log(
            f"{ACTORS_NAME}: stored form is {'canonical' if canonical else 'not canonical'} JSON"
        )
        desired, pending = self.plan_actors(actors, client_ids)
        if desired != actors and self.apply:
            if pending:
                raise Stop(f"actor bindings wait on client ids for {pending}", EXIT_FAILED)
            self.write_actors(desired)
        self.log(
            f"done: {'applied' if self.apply else 'would change'} "
            f"{', '.join(self.changes) or 'nothing (already provisioned)'}"
        )
        return EXIT_OK


# --- real probes ---------------------------------------------------------------


def healthz_url(resource: str) -> str:
    """The service's public ``/healthz`` on the origin of the Memory resource URL.

    The resource comes from ``ops/config/memory-auth0-onboarding.yaml`` (the
    hook provisioner's audience), so no service host is written in code.
    """

    parsed = urllib.parse.urlparse(resource)
    if parsed.scheme != "https" or not parsed.hostname:
        raise Stop(f"onboarding resource is not an https URL: {resource!r}", EXIT_FAILED)
    return f"https://{parsed.netloc}/healthz"


def live_package_version(resource: str) -> str | None:
    import safe_https  # noqa: PLC0415 - ops/lib is not a package

    url = healthz_url(resource)
    host = urllib.parse.urlparse(url).hostname or ""
    request = urllib.request.Request(url, headers={"Accept": "application/json"})
    try:
        response = safe_https.https_exchange(
            request, timeout=15.0, allowed_hosts=frozenset({host}), label="memory-healthz"
        )
        payload = json.loads(response.read().decode("utf-8"))
    except (OSError, ValueError, urllib.error.URLError):
        return None
    return str(payload.get("package_version") or "") or None


def profile_source_refs() -> list[str]:
    import subprocess  # noqa: PLC0415

    import yaml  # noqa: PLC0415

    result = subprocess.run(  # noqa: S603 - fixed argv, gh REST read only
        [
            "gh",
            "api",
            f"repos/{MEMORY_REPO}/contents/{PROFILE_PATH}?ref=main",  # noqa: S607
            "-H",
            "Accept: application/vnd.github.raw",
        ],
        capture_output=True,
        text=True,
        timeout=30,
        check=False,
    )
    if result.returncode != 0:
        raise Stop(f"cannot read {MEMORY_REPO}@main {PROFILE_PATH}", EXIT_FAILED)
    profile = yaml.safe_load(result.stdout) or {}
    refs: list[str] = []
    for target in (profile.get("targets") or {}).values():
        refs.extend(str(ref) for ref in (target or {}).get("allowed_source_refs") or [])
    return refs


def native_clients_main(*, apply: bool) -> int:
    import capability_bind as cb  # noqa: PLC0415

    domain, mgmt_id, mgmt_secret = (cb.bind(name) for name in MANAGEMENT_NAMES)
    if not (domain and mgmt_id and mgmt_secret):
        missing = [n for n in MANAGEMENT_NAMES if not cb.bind_status(n).get("bound")]
        raise Stop(f"Auth0 management credentials do not bind: {missing}", EXIT_FAILED)
    domain = domain.strip().removeprefix("https://").rstrip("/")
    onboarding = oauth.load_onboarding()
    if domain != onboarding["issuer"]["domain"]:
        raise Stop("management domain is not the onboarding issuer domain", EXIT_FAILED)
    actors, surfaces = canonical_identity_ids()
    return NativeClientProvisioner(
        onboarding=onboarding,
        domain=domain,
        management_id=mgmt_id,
        management_secret=mgmt_secret,
        http=https_json(domain),
        infisical=infisical_as_this_identity(),
        memory_project=load_targets().memory_project,
        actors=actors,
        surfaces=surfaces,
        apply=apply,
    ).run()


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument(
        "--apply", action="store_true", help="write the derived grants (default: dry run)"
    )
    parser.add_argument(
        "--ahead-of-release",
        action="store_true",
        help="allow --apply before the live service carries the token (see guard)",
    )
    extra = parser.add_mutually_exclusive_group()
    extra.add_argument(
        "--keep-extra", action="store_true", help="append non-registry entries after the token"
    )
    extra.add_argument("--drop-extra", action="store_true", help="drop non-registry entries")
    parser.add_argument(
        "--authority",
        type=Path,
        default=DEFAULT_AUTHORITY,
        help="Quantum-L9/.github checkout (default: the SessionStart authority checkout)",
    )
    parser.add_argument(
        "--native-clients",
        action="store_true",
        help="provision the pending native OAuth clients and their actor bindings instead",
    )
    args = parser.parse_args(argv)
    try:
        if args.native_clients:
            return native_clients_main(apply=args.apply)
        targets = load_targets()
        return Provisioner(
            project=targets.memory_project,
            infisical=infisical_as_this_identity(),
            covered=registry_namespaces(args.authority),
            live_version=lambda: live_package_version(targets.audience),
            profile_refs=profile_source_refs,
            apply=args.apply,
            ahead_of_release=args.ahead_of_release,
            keep_extra=args.keep_extra,
            drop_extra=args.drop_extra,
        ).run()
    except Stop as stop:
        print(f"STOP: {stop}", file=sys.stderr)
        return stop.code


if __name__ == "__main__":
    raise SystemExit(main())
